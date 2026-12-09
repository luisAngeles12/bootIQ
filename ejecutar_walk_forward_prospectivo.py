"""Offline walk-forward prediction on frozen development V1 only."""
import argparse
import json
from collections import Counter
from dataclasses import asdict
from math import isfinite
from auditar_variables_prospectivas import collect
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from ventanas_prospectivas import folds
from modelos_probabilisticos_prospectivos import train, MODELS


def run(rows, *, start, end):
    rows=tuple(rows)
    windows=folds(rows,start=start,end=end)
    predictions=[]
    diagnostics=[]
    seen=set()
    for window in windows:
        models={name:train(window.training,cutoff=window.start,name=name)
                for name in MODELS}
        counts={m.training_count for m in models.values()}
        if counts!={len(window.training)}:
            raise ValueError("TRAINING_COHORT_MISMATCH")
        diagnostics.append(dict(start=window.start,end=window.end,
                                training_count=len(window.training),
                                prediction_count=len(window.prediction),
                                latest_training_maturity=max(r["maturity_ts"] for r in window.training),
                                models={name:asdict(m) for name,m in models.items()}))
        for r in window.prediction:
            key=(r["asset"],r["signal_ts"])
            if key in seen:
                raise ValueError("DUPLICATE_PREDICTION")
            seen.add(key)
            probs={name:m.predict_call(r["features"]) for name,m in models.items()}
            if not all(isfinite(p) and 0<=p<=1 for p in probs.values()):
                raise ValueError("INVALID_PROBABILITY")
            predictions.append(dict(asset=key[0],signal_ts=key[1],
                                    fold_start=window.start,probabilities=probs))
    # Join labels only after all prediction records have been generated.
    # Later folds legitimately train on earlier matured labels.
    labels={(r["asset"],r["signal_ts"]):r for r in rows}
    for p in predictions:
        r=labels[(p["asset"],p["signal_ts"])]
        p["outcome"]=r["outcome"]
        p["maturity_ts"]=r["maturity_ts"]
    return dict(status="DEVELOPMENT_ONLY",models=list(MODELS),folds=diagnostics,
                opportunities=len(predictions),
                outcomes=dict(Counter(p["outcome"] for p in predictions)),
                predictions=predictions,evaluation_sealed=True,
                authorizes_trades=False,authorizes_learning=False,
                limitations=["Probabilities conditional on binary outcomes",
                             "Development folds are not independent validation",
                             "No operational decision or profitability assessment"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=parser.parse_args()
    candles=load_development(args.source)
    rows=collect(candles,start=FRONTERA,end=CORTE_DESARROLLO)
    report=run(rows,start=FRONTERA,end=CORTE_DESARROLLO)
    expected={"CALL":10001,"PUT":9999,"FLAT":270,"MISSING":9}
    if (len(rows)!=20654 or report["opportunities"]!=20279 or
        report["outcomes"]!=expected or
        [f["prediction_count"] for f in report["folds"]]!=[7132,7132,6015]):
        raise ValueError("DEVELOPMENT_WALK_FORWARD_RECONCILIATION_FAILED")
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
