"""Descriptive error decomposition of existing development forecasts."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, pvariance
from metricas_probabilisticas_prospectivas import evaluate, metrics
from modelos_probabilisticos_prospectivos import MODELS
from ejecutar_investigacion_prospectiva import FRONTERA, CORTE_DESARROLLO


def decompose(rows, name):
    binary=[r for r in rows if r["outcome"] in ("CALL","PUT")]
    if not binary:
        raise ValueError("EMPTY_BINARY_COHORT")
    y=[int(r["outcome"]=="CALL") for r in binary]
    p=[r["probabilities"][name] for r in binary]
    q=[r["probabilities"]["M5"] for r in binary]
    if min(q)!=max(q):
        raise ValueError("NONCONSTANT_FOLD_PRIOR")
    prior=q[0]
    # Exact identity: BS(p)-BS(.5) = BS(q)-BS(.5)
    # + mean((p-q)^2) + 2 mean((p-q)(q-y)).
    prior_penalty=fmean((v-a)**2-(.5-a)**2 for v,a in zip(q,y))
    dispersion=fmean((v-b)**2 for v,b in zip(p,q))
    cross=2*fmean((v-b)*(b-a) for v,b,a in zip(p,q,y))
    excess=fmean((v-a)**2-(.5-a)**2 for v,a in zip(p,y))
    if abs(excess-prior_penalty-dispersion-cross)>1e-12:
        raise ValueError("DECOMPOSITION_MISMATCH")
    # Centering around neutral is a counterfactual diagnostic, not a fitted model.
    centered=[max(0.,min(1.,v-prior+.5)) for v in p]
    confident=[(r,v) for r,v in zip(binary,p) if max(v,1-v)>=.60]
    return dict(n=len(y),prior_call=prior,observed_call=fmean(y),
                mean_call=fmean(p),probability_variance=pvariance(p),
                prior_penalty=prior_penalty,deviation_squared=dispersion,
                interaction_term=cross,brier_excess=excess,
                original=metrics(y,p),neutral_centered_diagnostic=metrics(y,centered),
                confident_binary=len(confident),
                confident_accuracy=fmean((v>=.5)==(r["outcome"]=="CALL") for r,v in confident) if confident else None,
                confident_mean=fmean(max(v,1-v) for _,v in confident) if confident else None)


def diagnose(rows):
    rows=list(rows)
    evaluate(rows)
    grouped=defaultdict(list)
    for r in rows:
        grouped[r["fold_start"]].append(r)
    by_fold={str(k):dict(opportunities=len(v),models={name:decompose(v,name) for name in MODELS})
             for k,v in sorted(grouped.items())}
    pooled={}
    for name in MODELS:
        parts=[v["models"][name] for v in by_fold.values()]
        n=sum(p["n"] for p in parts)
        pooled[name]={k:sum(p[k]*p["n"] for p in parts)/n
                      for k in ("prior_penalty","deviation_squared","interaction_term","brier_excess")}
        pooled[name]["n"]=n
    return dict(status="DEVELOPMENT_ONLY",by_fold=by_fold,pooled_decomposition=pooled,
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Algebraic attribution, not proof of causal sample-size effects",
                             "Neutral centering is exploratory and not eligible for promotion",
                             "Only three dependent development days; no independent evidence"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",default="walk_forward_desarrollo_v1.json")
    args=p.parse_args()
    raw=Path(args.input).read_bytes()
    source=json.loads(raw.decode("utf-8"))
    if (source.get("status")!="DEVELOPMENT_ONLY" or source.get("evaluation_sealed") is not True
        or source.get("authorizes_trades") is not False or source.get("authorizes_learning") is not False
        or source.get("models")!=list(MODELS)):
        raise ValueError("INVALID_DEVELOPMENT_REPORT")
    rows=source["predictions"]
    if len(rows)!=20279 or Counter(r["outcome"] for r in rows)!={"CALL":10001,"PUT":9999,"FLAT":270,"MISSING":9}:
        raise ValueError("DEVELOPMENT_COHORT_MISMATCH")
    if any(not FRONTERA<=r["signal_ts"] or r["maturity_ts"]>=CORTE_DESARROLLO for r in rows):
        raise ValueError("OUTSIDE_DEVELOPMENT")
    report=diagnose(rows)
    report["input_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
