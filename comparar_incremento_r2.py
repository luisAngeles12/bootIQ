"""Offline matched comparison; never grants trading authorization.

Fixed WAIT_3, observed CSV trend and IA level. Missing IA is reported,
and both LOW/HIGH assumptions are evaluated separately as sensitivity.
The original technical functions are used without modifying their code.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from auditoria_causal_m1 import preparar_registros
from auditar_geometria_m1 import load_candles
from evaluar_confirmaciones_secuenciales import COHORT, first_confirmation, label, metrics
from motor_protocolos import _protocolo_sweep, _protocolo_pullback

SCENARIOS = ("observed","missing_low","missing_high")
LEVELS = {"premium","alto","medio","bajo","muy_bajo","error"}


def compare_window(velas, row, scenario):
    if scenario not in SCENARIOS:
        raise ValueError("INVALID_SCENARIO")
    s = dict(row)
    direction = s["direccion"].strip().lower()
    if direction not in ("call","put"):
        raise ValueError("INVALID_DIRECTION")
    family, subtype = (s[k].strip().upper() for k in ("protocolo_sugerido","subtipo_setup"))
    if (family,subtype) not in COHORT:
        raise ValueError("INVALID_COHORT")
    if s["calidad_mercado"].strip().upper() not in ("NORMAL","LIMPIO"):
        return None,None,"QUALITY_EXCLUDED"
    trend = (s.get("tendencia") or s.get("estado_tendencia") or "").strip().lower()
    if family == "PROTOCOLO_PULLBACK" and not trend:
        return None,None,"MISSING_TREND"
    if family == "PROTOCOLO_PULLBACK" and "agotada" in trend:
        return None,None,"STRUCTURAL_CANCEL"
    level = str(s.get("nivel_confirmacion_ia") or "").strip().lower()
    if family == "PROTOCOLO_PULLBACK" and level not in LEVELS:
        if scenario == "observed":
            return None,None,"MISSING_IA"
        level = "alto" if scenario == "missing_high" else "bajo"
    s.update(direccion=direction,subtipo_setup=subtype,
             accion_confirmacion_ia="ESPERAR_3",nivel_confirmacion_ia=level)
    fn = _protocolo_sweep if family == "PROTOCOLO_SWEEP" else _protocolo_pullback
    official,reason = fn(velas,2,s)
    r2 = first_confirmation(velas[:6],direction,"R2",3)
    for j in (official,r2):
        if j is not None and not 3 <= j <= 5:
            raise ValueError("INVALID_CONFIRMATION_INDEX")
    return official,r2,"COMPARABLE"


def summarize(data,payout):
    groups=Counter()
    outputs=defaultdict(list)
    timing=Counter()
    paired=Counter()
    days=defaultdict(list)
    for original,r2,direction,velas,day in data:
        def result(j):
            return label(velas[j]["close"],velas[j+1]["close"],direction)
        group = ("both" if original is not None and r2 is not None else
                 "original_only" if original is not None else
                 "r2_only" if r2 is not None else "neither")
        groups[group]+=1
        if original is not None:
            outputs["original"].append(result(original))
        if r2 is not None:
            outputs["r2"].append(result(r2))
        if group=="both":
            timing["same" if original==r2 else "r2_earlier" if r2<original else "r2_later"]+=1
            paired[result(original)+"_to_"+result(r2)]+=1
        if group=="r2_only":
            outputs["r2_only"].append(result(r2))
        if group=="original_only":
            outputs["original_only"].append(result(original))
        if original is not None or r2 is not None:
            # First available confirmation, never use later knowledge to choose.
            j=min(x for x in (original,r2) if x is not None)
            outputs["union_first"].append(result(j))
            days[day].append(result(j))
    stats={k:metrics(outputs[k],payout) for k in
           ("original","r2","original_only","r2_only","union_first")}
    return {"groups":{k:groups[k] for k in ("both","original_only","r2_only","neither")},
            "timing":dict(timing),"paired":dict(paired),"metrics":stats,
            "union_incremental_pnl":round(stats["union_first"]["pnl_units"]-stats["original"]["pnl_units"],8),
            "union_by_day":{d:metrics(v,payout) for d,v in sorted(days.items())}}


def evaluate(rows,candles,payout=.83):
    if not 0 < payout <= 1:
        raise ValueError("INVALID_PAYOUT")
    rows=list(rows)
    events=preparar_registros(rows)
    index={(int(r["fecha_senal"]),r["activo"].strip().upper()):r for r in rows}
    data=defaultdict(list)
    statuses=defaultdict(Counter)
    cohort=0
    missing=0
    for t,asset,_,original in events:
        row=index[t,asset]
        if row["calidad_mercado"].strip().upper() not in ("NORMAL","LIMPIO"):
            continue
        if tuple(row[k].strip().upper() for k in ("protocolo_sugerido","subtipo_setup")) not in COHORT:
            continue
        cohort+=1
        timestamps=[t+60*i for i in range(-3,4)]
        raw=[candles.get((asset,ts)) for ts in timestamps]
        if any(v is None for v in raw):
            missing+=1
            continue
        velas=[dict(zip(("open","max","min","close"),v),**{"from":ts})
               for ts,v in zip(timestamps,raw)]
        direction=row["direccion"].strip().lower()
        if direction not in ("call","put") or label(velas[2]["close"],velas[3]["close"],direction)!=original:
            raise ValueError("IMMEDIATE_LABEL_MISMATCH")
        day=datetime.fromtimestamp(t,timezone.utc).date().isoformat()
        for scenario in SCENARIOS:
            a,b,status=compare_window(velas,row,scenario)
            statuses[scenario][status]+=1
            if status=="COMPARABLE":
                data[scenario].append((a,b,direction,velas,day))
    return {"research_only":True,"cohort":cohort,"missing_window":missing,
            "scenarios":{s:{"status":dict(statuses[s]),**summarize(data[s],payout)} for s in SCENARIOS},
            "warning":"Technical comparison only; fixed WAIT_3 and CSV context, not full decision replay. All source signals may be vetoed. Missing IA sensitivity is not observed data. Overlapping hypothetical close-to-close M1 outcomes, no broker fills or production authorization."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",required=True)
    p.add_argument("--candles",required=True)
    p.add_argument("--payout",type=float,default=.83)
    args=p.parse_args()
    with open(args.csv,encoding="utf-8-sig",newline="") as f:
        print(json.dumps(evaluate(csv.DictReader(f),load_candles(args.candles),args.payout),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
