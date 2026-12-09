"""Offline descriptive development report. No live decisions or model selection."""
import argparse
import json
from collections import Counter, defaultdict
from statistics import fmean
from pathlib import Path
from metricas_probabilisticas_prospectivas import evaluate, REFERENCES
from evaluar_validacion_independiente import wilson_lower
from ejecutar_investigacion_prospectiva import FRONTERA, CORTE_DESARROLLO

THRESHOLDS = (50,55,60,65,70,75)


def confidence(p):
    return max(p,1-p)


def describe(rows, total):
    counts=Counter()
    for r,p in rows:
        outcome=r["outcome"]
        direction="CALL" if p>=.5 else "PUT"
        result=outcome if outcome in ("FLAT","MISSING") else ("WIN" if outcome==direction else "LOSS")
        counts[result]+=1
    w,l=counts["WIN"],counts["LOSS"]
    n=w+l
    return dict(selected=len(rows),wins=w,losses=l,flat=counts["FLAT"],missing=counts["MISSING"],
                binary=n,coverage=len(rows)/total if total else None,
                winrate=w/n if n else None,
                wilson_lower=wilson_lower(w,n) if n else None,
                mean_confidence=fmean(confidence(p) for _,p in rows) if rows else None,
                pnl83_units=(83*w-100*l)/100,
                pnl75_units=(75*w-100*l)/100,
                pnl83_flat_loss_units=(83*w-100*(l+counts["FLAT"]))/100)


def report(rows):
    rows=list(rows)
    scores=evaluate(rows)
    groups=defaultdict(list)
    for r in rows:
        groups[r["signal_ts"]].append(r)
    # Fixed alphabetical representative per minute, independent of scores and labels.
    # Same representative for every model, including neutral, to avoid ranking confounding.
    representatives=[min(group,key=lambda r:r["asset"]) for _,group in sorted(groups.items())]
    result={}
    for name in REFERENCES:
        scored=[(r,.5 if name=="NEUTRAL" else r["probabilities"][name]) for r in representatives]
        levels={}
        for pct in THRESHOLDS:
            chosen=[(r,p) for r,p in scored if confidence(p)>=pct/100]
            summary=describe(chosen,len(representatives))
            summary["asset_minute_coverage"]=len(chosen)/len(rows)
            summary["by_fold"]={}
            for f in sorted({r["fold_start"] for r in representatives}):
                cohort=[(r,p) for r,p in scored if r["fold_start"]==f]
                summary["by_fold"][str(f)]=describe([(r,p) for r,p in chosen if r["fold_start"]==f],len(cohort))
            levels[str(pct)]=summary
        result[name]=levels
    return dict(status="DEVELOPMENT_ONLY",probability_metrics=scores,
                asset_minute_opportunities=len(rows),representative_minutes=len(representatives),
                confidence_cohorts=result,evaluation_sealed=True,
                authorizes_trades=False,authorizes_learning=False,
                limitations=["Fixed alphabetical representative is a descriptive control, not live ranking",
                             "Selection uses no outcome, including FLAT or MISSING",
                             "Payouts hypothetical; FLAT assumed zero in primary PnL, missing unresolved",
                             "Wilson bound descriptive; temporal dependence not controlled",
                             "Thresholds exploratory; no promotion or independent validation"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",default="walk_forward_desarrollo_v1.json")
    args=p.parse_args()
    source=json.loads(Path(args.input).read_text(encoding="utf-8"))
    if (source.get("status")!="DEVELOPMENT_ONLY" or source.get("evaluation_sealed") is not True
        or source.get("authorizes_trades") is not False or source.get("authorizes_learning") is not False
        or source.get("models")!=list(REFERENCES[1:])):
        raise ValueError("INVALID_DEVELOPMENT_REPORT")
    rows=source["predictions"]
    if len(rows)!=20279 or Counter(r["outcome"] for r in rows)!={"CALL":10001,"PUT":9999,"FLAT":270,"MISSING":9}:
        raise ValueError("DEVELOPMENT_COHORT_MISMATCH")
    if any(not FRONTERA<=r["signal_ts"] or r["maturity_ts"]>=CORTE_DESARROLLO for r in rows):
        raise ValueError("OUTSIDE_DEVELOPMENT")
    print(json.dumps(report(rows),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
