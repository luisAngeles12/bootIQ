"""Same fixed geometry, historical OHLC proxy only, no validation or orders."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from contrastar_archivos_m1 import load_archive, exclude_overlaps
from cribar_compresion_m1 import ASSETS, proxy_label, validate_bar
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates
from auditar_robustez_familias_intravela import blocks_by_unique_minute, summary

NAME="GEO_FALSA_RUPTURA_2"


def screen(bars,asset,session):
    for b in bars:validate_bar(b)
    if any(a["from"]>=b["from"] for a,b in zip(bars,bars[1:])):
        raise ValueError("INVALID_BAR_ORDER")
    rows=[];coverage=Counter()
    for i in range(24,len(bars)):
        h,target=bars[i-24:i],bars[i]
        if any(a["from"]+60!=b["from"] for a,b in zip(h,h[1:]+[target])):
            continue
        regime=diagnosticar_contexto(h)["estado"]
        if regime not in ("RANGO","MIXTO"):
            continue
        coverage[regime]+=1
        d=candidates(h,regime)[NAME]
        if d:
            rows.append(dict(asset=asset,session=session,minute=target["from"],direction=d,
                             regime=regime,labels={"100":proxy_label(target,d)}))
    return rows,coverage


def metrics(rows):
    b=blocks_by_unique_minute(rows)
    x=b["unique_minute_outcomes"]; n=x["candidates"]; w=x["DIRECTIONAL_MATCH"]
    return dict(candidates=n,matches=w,fraction=w/n if n else None,flat=x["FLAT"],
                collision_candidates=b["collision_candidates"],pnl_075=(175*w-100*n)/100,
                complete_blocks=b["complete_blocks"],
                passing_blocks=sum(z["complete"] and z["DIRECTIONAL_MATCH"]>=12 for z in b["blocks"]))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(); plan=json.loads(a.plan.read_bytes())
    if plan["purpose"]!="ALL_ARCHIVE_PORTABILITY_STRESS_ONLY" or len({z["sha256"] for z in plan["archives"]})!=len(plan["archives"]):
        raise ValueError("INVALID_PLAN")
    sources=exclude_overlaps([s for z in plan["archives"] for s in load_archive(a.plan.parent/z["path"],z["sha256"])])
    rows=[]; coverage=defaultdict(Counter)
    for s in sources:
        r,c=screen(s["bars"],s["asset"],s["sha256"])
        for x in r:x["archive"]=s["archive"]
        rows.extend(r)
        coverage["ALL"].update(c)
        if s["asset"] in ASSETS:coverage["EXISTING_FIVE"].update(c)
    result=dict(status="DEVELOPMENT_M1_PROXY_ONLY",authorizes_trades=False,authorizes_learning=False,
                evaluation_sealed=True,confirmatory_evidence=False,sources=len(sources),
                coverage={k:dict(v) for k,v in coverage.items()},results={})
    for scope in ("ALL","EXISTING_FIVE"):
        # Collision removal before selecting the regime; never choose a winner after outcome.
        subset=[r for r in rows if scope=="ALL" or r["asset"] in ASSETS]
        counts=Counter(r["minute"] for r in subset)
        subset=[r for r in subset if counts[r["minute"]]==1]
        result["results"][scope]={}
        for regime in ("RANGO","MIXTO"):
            selected=[r for r in subset if r["regime"]==regime]
            result["results"][scope][regime]=dict(total=metrics(selected),
                by_archive={k:metrics([r for r in selected if r["archive"]==k])
                            for k in sorted({s["archive"] for s in sources})})
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
