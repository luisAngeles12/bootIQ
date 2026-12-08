"""Offline development V1 integration; no holdout or production access."""
import argparse
import csv
import hashlib
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from motor_causal_prospectivo import Candle, replay
from comparar_modelos_prospectivos import compare
from preparar_particiones_prospectivas import (
    FRONTERA, CORTE_DESARROLLO, HASHES_INICIALES, LOTE_INICIAL,
)

SOURCE_MANIFEST_HASH = "44e6b5a5cf204506084546530b1e2cd93c2e0f9fcf71e1a084172f52db6d8473"


def load_development(folder):
    folder=Path(folder)
    m=json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
    if (m.get("partition")!="development_only" or m.get("source_batch")!=LOTE_INICIAL
        or m.get("source_manifest_sha256")!=SOURCE_MANIFEST_HASH
        or m.get("start")!=FRONTERA or m.get("end_exclusive")!=CORTE_DESARROLLO
        or m.get("evaluation_sealed") is not True or m.get("evaluation_start") is not None
        or m.get("authorizes_trades") is not False or m.get("authorizes_learning") is not False):
        raise ValueError("INVALID_DEVELOPMENT_MANIFEST")
    assets=set()
    names=set()
    candles=[]
    for item in m["files"]:
        asset,name=item["asset"],item["file"]
        if asset not in HASHES_INICIALES or asset in assets or Path(name).name!=name or name in names:
            raise ValueError("INVALID_FILE_ID")
        data=(folder/name).read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        if digest!=HASHES_INICIALES[asset] or digest!=item["sha256"] or digest!=item["source_sha256"]:
            raise ValueError("HASH_MISMATCH")
        records=[]
        for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
            t=int(r["from"])
            if r["activo"]!=asset or r["tipo"]!="turbo" or not FRONTERA<=t<CORTE_DESARROLLO:
                raise ValueError("INVALID_SOURCE_ROW")
            records.append(Candle(asset,t,float(r["open"]),float(r["close"]),float(r["max"]),float(r["min"]),float(r["volume"])))
        ts=[c.opened for c in records]
        if not ts or ts!=sorted(set(ts)) or len(ts)!=item["candles"] or ts[0]!=item["first"] or ts[-1]!=item["last"]:
            raise ValueError("INVALID_SOURCE_SEQUENCE")
        candles.extend(records)
        assets.add(asset)
        names.add(name)
    if assets!=set(HASHES_INICIALES) or names!={p.name for p in folder.glob("*.csv")}:
        raise ValueError("INCOMPLETE_SOURCE")
    return candles


def calendar(start,end):
    first=datetime.fromtimestamp(start,timezone.utc).date()
    last=datetime.fromtimestamp(end-1,timezone.utc).date()
    return [(first+timedelta(days=i)).isoformat() for i in range((last-first).days+1)]


def integrate(candles, candidate, baseline, *, start, end, warmup=30):
    candles=tuple(candles)
    a=replay(candles,candidate,start=start,end=end,warmup=warmup)
    b=replay(candles,baseline,start=start,end=end,warmup=warmup)
    if a["eligible"]!=b["eligible"]:
        raise ValueError("UNIVERSE_MISMATCH")
    prices={(c.asset,c.opened):c.close for c in candles if c.opened+60<end}
    decisions=[{(d.asset,d.signal_ts):d.action for d in r["decisions"]} for r in (a,b)]
    rows=[]
    missing=[]
    for asset,t in sorted(a["eligible"],key=lambda k:(k[1],k[0])):
        key=(asset,t)
        entry=prices[(asset,t-60)]
        close=prices.get(key)
        ca,ba=(d.get(key,"SKIP") for d in decisions)
        if close is None:
            missing.append({"asset":asset,"signal_ts":t,"candidate":ca,"baseline":ba})
            continue
        outcome="CALL" if close>entry else "PUT" if close<entry else "FLAT"
        rows.append(dict(id=f"{asset}:{t}",asset=asset,signal_ts=t,maturity_ts=t+60,
                         outcome=outcome,candidate=ca,baseline=ba))
    for index,result in enumerate((a,b)):
        name=("candidate","baseline")[index]
        actual={(x.decision.asset,x.decision.signal_ts):x.outcome for x in result["resolved"]}
        expected={(r["asset"],r["signal_ts"]):r["outcome"] for r in rows if r[name]!="SKIP"}
        unresolved={(d.asset,d.signal_ts) for d in result["missing"]}
        expected_missing={(r["asset"],r["signal_ts"]) for r in missing if r[name]!="SKIP"}
        if actual!=expected or unresolved!=expected_missing:
            raise ValueError("REPLAY_LABEL_MISMATCH")
    report=compare(rows,calendar(start,end))
    total=len(a["eligible"])
    report["full_eligible_opportunities"]=total
    report["missing_outcome_opportunities"]=len(missing)
    for i,name in enumerate(("candidate","baseline")):
        report["models"][name]["full_action_coverage"]=len(decisions[i])/total if total else None
        report["models"][name]["missing_selected"]=sum(r[name]!="SKIP" for r in missing)
    report["status"]="DEVELOPMENT_ONLY"
    report["partial_gates_use_resolved_universe"]=True
    report["evaluation_sealed"]=True
    report["authorizes_trades"]=False
    report["authorizes_learning"]=False
    return report


def abstain(opportunities,matured):
    return None


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    candles=load_development(args.source)
    # Smoke test only: no experimental predictive rule is selected here.
    report=integrate(candles,abstain,abstain,start=FRONTERA,end=CORTE_DESARROLLO)
    report["experiment"]="integration_smoke_abstain_vs_abstain"
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
