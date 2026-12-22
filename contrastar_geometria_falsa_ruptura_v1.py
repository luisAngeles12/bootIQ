"""Compare fixed geometric descriptors of prior development candidates.
No cutoffs, new setups, labels or optimization.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import quantiles, median

from contrastar_archivos_m1 import load_archive,exclude_overlaps
from cribar_compresion_m1 import ASSETS
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates
from auditar_falsa_ruptura_recepcion_v1 import NAME,geometry,unique_minutes

FEATURES=("sweep","room","distance","recovery")


def describe(rows):
    result={}
    for n in FEATURES:
        v=[r["geometry"][n] for r in rows]
        result[n]=dict(n=len(v),median=median(v) if v else None,
                       quartiles=quantiles(v,n=4,method="inclusive") if len(v)>1 else None)
    return result


def scan(s):
    bars=s["bars"];out=[]
    for i in range(24,len(bars)):
        h,target=bars[i-24:i],bars[i]
        if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[target])):continue
        regime=diagnosticar_contexto(h)["estado"]
        d=candidates(h,regime)[NAME]
        if d:
            out.append(dict(asset=s["asset"],minute=target["from"],regime=regime,
                            geometry=geometry(h,d)))
    return out


def cohorts(rows):
    return {r:describe([x for x in rows if x["regime"]==r]) for r in ("MIXTO","RANGO")}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path)
    p.add_argument("reports",nargs=3,type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    plan=json.loads(a.plan.read_bytes())
    if plan["purpose"]!="ALL_ARCHIVE_PORTABILITY_STRESS_ONLY" or len({z["sha256"] for z in plan["archives"]})!=len(plan["archives"]):
        raise ValueError("INVALID_PLAN")
    sources=exclude_overlaps([s for z in plan["archives"] for s in load_archive(a.plan.parent/z["path"],z["sha256"])])
    rows=[]
    for s in sources:rows.extend(scan(s))
    historical={}
    for k,v in (("ALL",rows),("EXISTING_FIVE",[x for x in rows if x["asset"] in ASSETS])):
        historical[k]=cohorts(unique_minutes(v))
    live=[];seen=set()
    for report in a.reports:
        d=json.loads(report.read_bytes())
        if (d["status"]!="DEVELOPMENT_RECEIPT_LATENCY_ONLY" or d["authorizes_trades"] is not False or
            d["authorizes_learning"] is not False or d["evaluation_sealed"] is not True or
            d["baseline_equivalent"] is not True or d["session"] in seen):
            raise ValueError("INVALID_REPORT")
        seen.add(d["session"])
        live.extend(r for r in unique_minutes(d["signals"]) if r["receipt_status"]=="CONTEXT_IDENTICAL")
    result=dict(status="DEVELOPMENT_GEOMETRY_DISTRIBUTION_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,confirmatory_evidence=False,
                historical=historical,live_strict_receipt=cohorts(live))
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
