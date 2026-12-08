"""Matched descriptive comparison, offline development only."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from ejecutar_investigacion_prospectiva import load_development
from motor_causal_prospectivo import Opportunity
from referencias_prospectivas import MODELS, reference
from evaluar_validacion_independiente import wilson_lower, day_utc
from preparar_particiones_prospectivas import FRONTERA, CORTE_DESARROLLO

RESULT="backtest_bootiq_9X14_CANONICO.csv"


def summarize(rows, model):
    counts=Counter("FLAT" if x["outcome"]=="FLAT" else
                   "WIN" if x[model]==x["outcome"] else "LOSS" for x in rows)
    w,l,f=(counts[k] for k in ("WIN","LOSS","FLAT"))
    n=w+l
    return dict(wins=w,losses=l,flat=f,n=n,winrate=w/n if n else None,
                wilson_lower_95=wilson_lower(w,n) if n else None,
                pnl_83=round(.83*w-l,2),pnl_75=round(.75*w-l,2),
                legacy_winrate=w/(n+f) if n+f else None,
                legacy_pnl_83=round(.83*w-l-f,2))


def compare_matched(candles, records):
    prices={(c.asset,c.opened):c for c in candles}
    rows=[]
    seen=set()
    boundary_exclusions=[]
    for record in records:
        a=record["activo"]
        t=int(record["fecha_senal"])
        key=(a,t)
        d=record["direccion"].strip().upper()
        if key in seen or t%60 or not FRONTERA<=t or t>=CORTE_DESARROLLO or d not in ("CALL","PUT"):
            raise ValueError("INVALID_SIGNAL_ID")
        if record["estado_operacion"]!="CANCELADA_CEREBRO":
            raise ValueError("UNEXPECTED_NON_COLD_START_RECORD")
        seen.add(key)
        history=tuple(prices.get((a,t-60*i)) for i in range(181,0,-1))
        target=prices.get(key)
        if any(c is None for c in history) or target is None:
            raise ValueError("MISSING_CONTIGUOUS_CANDLES")
        entry=history[-1].close
        outcome="CALL" if target.close>entry else "PUT" if target.close<entry else "FLAT"
        legacy="WIN" if d==outcome else "LOSS"
        if record["resultado_hipotetico"].strip().upper()!=legacy:
            raise ValueError("LEGACY_LABEL_MISMATCH")
        o=Opportunity(a,t,history[-30:])
        row=dict(asset=a,t=t,outcome=outcome,M4=d,pattern=record["patron"])
        for name in MODELS:
            row[name]=reference(name)((o,),())[1]
        if t+60==CORTE_DESARROLLO:
            boundary_exclusions.append({"asset":a,"signal_ts":t,"maturity_ts":t+60,"reason":"MATURITY_AT_EXCLUSIVE_END"})
            continue
        rows.append(row)
    if not rows:
        raise ValueError("EMPTY_COHORT")
    rows.sort(key=lambda x:(x["t"],x["asset"]))
    groups=defaultdict(list)
    for row in rows:
        groups[row["t"]].append(row)
    # Deterministic asset tie-break, not the production ranking.
    nonoverlap=[group[0] for group in groups.values()]
    models=(*MODELS,"M4")
    def report(cohort):
        out={}
        for name in models:
            s=summarize(cohort,name)
            s["daily"]={day:summarize([x for x in cohort if day_utc(x["t"])==day],name)
                        for day in sorted({day_utc(x["t"]) for x in cohort})}
            s["assets"]={a:summarize([x for x in cohort if x["asset"]==a],name)
                         for a in sorted({x["asset"] for x in cohort})}
            out[name]=s
        return out
    return {"status":"DEVELOPMENT_ONLY","signals":len(rows),"label_mismatches":0,
            "input_signals":len(seen),"boundary_exclusions":boundary_exclusions,
            "boundary_exclusion_count":len(boundary_exclusions),
            "simultaneous_minutes":sum(len(g)>1 for g in groups.values()),
            "nonoverlap_signals":len(nonoverlap),"all_matched":report(rows),
            "nonoverlap_matched":report(nonoverlap),
            "patterns_m4":{p:summarize([x for x in rows if x["pattern"]==p],"M4")
                           for p in sorted({x["pattern"] for x in rows})},
            "authorizes_trades":False,"authorizes_learning":False,
            "evaluation_sealed":True,
            "limitations":["conditional on recorded M4 signals, not full market coverage",
                           "nonoverlap tie-break alphabetical, not official rank",
                           "all-matched rows may overlap; Wilson is descriptive",
                           "all signals rejected; no actual executions or protocol efficacy measured",
                           "flat payoff zero assumed; legacy counts flat as loss"]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    p.add_argument("--m4",default="resultados_m4_desarrollo_v1")
    a=p.parse_args()
    folder=Path(a.m4)
    manifest=json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
    required={"status":"DEVELOPMENT_ONLY","reference":"M4_official_backtest_cold_start",
              "candles":21070,"assets":5,"memory":"absent","statistics_isolated":True,
              "authorizes_trades":False,"authorizes_learning":False,
              "evaluation_sealed":True,"full_top20":False,"live_parity":False,"result":RESULT}
    if any(manifest.get(k)!=v for k,v in required.items()):
        raise ValueError("INVALID_M4_MANIFEST")
    raw=(folder/RESULT).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=manifest.get("sha256"):
        raise ValueError("M4_HASH_MISMATCH")
    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    report=compare_matched(load_development(a.source),rows)
    report["m4_sha256"]=manifest["sha256"]
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
