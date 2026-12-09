"""Matched development-only family comparison with fixed logistic settings."""
import argparse
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import isfinite
from statistics import fmean, pstdev
import numpy as np
from variables_prospectivas import (FEATURE_NAMES,VOLATILITY_NAMES,MOMENTUM_NAMES,
    STRUCTURE_NAMES,LEVEL_NAMES,INTERACTION_NAMES,ALL_FEATURE_NAMES)
from preprocesar_variables_prospectivas import eligible_training, validate_features
from modelos_probabilisticos_prospectivos import logistic, sigmoid, train
from metricas_probabilisticas_prospectivas import metrics
from ventanas_prospectivas import folds
from auditar_variables_prospectivas import collect
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO

FAMILIES={"GEOMETRY":FEATURE_NAMES,"VOLATILITY":VOLATILITY_NAMES,
          "MOMENTUM":MOMENTUM_NAMES,"STRUCTURE":STRUCTURE_NAMES,
          "LEVELS":LEVEL_NAMES,"INTERACTIONS":INTERACTION_NAMES}
NAMES=("NEUTRAL","M5","M7")+tuple(FAMILIES)


@dataclass(frozen=True)
class FamilyModel:
    names: tuple
    means: tuple
    scales: tuple
    coefficients: tuple
    constants: tuple
    training_count: int
    iterations: int
    gradient_norm: float

    def vector(self,features):
        validate_features(features)
        return (1.,)+tuple((features[k]-a)/s for k,a,s in zip(self.names,self.means,self.scales))

    def predict(self,features):
        z=float(np.dot(self.coefficients,self.vector(features)))
        if not isfinite(z):
            raise ValueError("NONFINITE_LOGIT")
        return float(sigmoid(z))


def fit_family(rows, *, cutoff, family):
    if family not in FAMILIES:
        raise ValueError("INVALID_FAMILY")
    training=eligible_training(rows,cutoff)
    if len(training)<2:
        raise ValueError("INSUFFICIENT_TRAINING")
    for r in training:
        validate_features(r["features"])
    names,means,scales,constants=[],[],[],[]
    for k in FAMILIES[family]:
        values=[r["features"][k] for r in training]
        scale=pstdev(values)
        if not scale:
            constants.append(k)
            continue
        names.append(k)
        means.append(fmean(values))
        scales.append(scale)
    x=np.asarray([(1.,)+tuple((r["features"][k]-a)/s for k,a,s in zip(names,means,scales))
                  for r in training],dtype=float)
    y=np.asarray([r["outcome"]=="CALL" for r in training],dtype=float)
    if not y.any() or y.all():
        raise ValueError("TRAINING_SINGLE_CLASS")
    w,it,norm=logistic(x,y)
    return FamilyModel(tuple(names),tuple(means),tuple(scales),w,tuple(constants),len(training),it,norm)


def summarize(rows):
    binary=[r for r in rows if r["outcome"] in ("CALL","PUT")]
    y=[int(r["outcome"]=="CALL") for r in binary]
    result={}
    for name in NAMES:
        p=[r["probabilities"][name] for r in binary]
        s=metrics(y,p)
        if binary:
            wins=sum((v>=.5)==bool(a) for v,a in zip(p,y))
            losses=len(y)-wins
            s.update(wins=wins,losses=losses,pnl83=(83*wins-100*losses)/100,
                     pnl75=(75*wins-100*losses)/100)
        else:
            s.update(wins=0,losses=0,pnl83=0.,pnl75=0.)
        result[name]=s
    for s in result.values():
        for base in ("NEUTRAL","M5","M7"):
            s["brier_delta_vs_"+base]=s["brier"]-result[base]["brier"] if binary else None
    return dict(opportunities=len(rows),outcomes=dict(Counter(r["outcome"] for r in rows)),models=result)


def run(rows,*,start,end):
    rows=tuple(rows)
    schema=[k for names in FAMILIES.values() for k in names]
    if tuple(schema)!=ALL_FEATURE_NAMES or len(set(schema))!=40:
        raise ValueError("FAMILY_SCHEMA_MISMATCH")
    predictions=[]
    diagnostics=[]
    for fold in folds(rows,start=start,end=end):
        reference={n:train(fold.training,cutoff=fold.start,name=n) for n in ("M5","M7")}
        models={n:fit_family(fold.training,cutoff=fold.start,family=n) for n in FAMILIES}
        if any(m.training_count!=len(fold.training) for m in (*reference.values(),*models.values())):
            raise ValueError("TRAINING_COHORT_MISMATCH")
        diagnostics.append(dict(start=fold.start,end=fold.end,training_count=len(fold.training),
            prediction_count=len(fold.prediction),
            latest_training_maturity=max(r["maturity_ts"] for r in fold.training),
            families={n:dict(names=m.names,constants=m.constants,iterations=m.iterations,
                             gradient_norm=m.gradient_norm) for n,m in models.items()}))
        for r in fold.prediction:
            features=r["features"]
            p={"NEUTRAL":.5,**{n:m.predict_call(features) for n,m in reference.items()},
               **{n:m.predict(features) for n,m in models.items()}}
            if set(p)!=set(NAMES) or any(not isfinite(v) or not 0<=v<=1 for v in p.values()):
                raise ValueError("INVALID_PROBABILITY")
            predictions.append(dict(asset=r["asset"],signal_ts=r["signal_ts"],fold_start=fold.start,
                                    probabilities=p))
    if not predictions:
        raise ValueError("EMPTY_PREDICTIONS")
    labels={(r["asset"],r["signal_ts"]):r for r in rows}
    by_fold,by_asset=defaultdict(list),defaultdict(list)
    for r in predictions:
        r["outcome"]=labels[r["asset"],r["signal_ts"]]["outcome"]
        by_fold[str(r["fold_start"])].append(r)
        by_asset[r["asset"]].append(r)
    # Same representative per minute for all models, chosen without labels or scores.
    representatives={}
    for r in sorted(predictions,key=lambda r:(r["signal_ts"],r["asset"])):
        representatives.setdefault(r["signal_ts"],r)
    return dict(status="DEVELOPMENT_ONLY",models=list(NAMES),folds=diagnostics,
                overall=summarize(predictions),by_fold={k:summarize(v) for k,v in by_fold.items()},
                by_asset={k:summarize(v) for k,v in sorted(by_asset.items())},
                representative_minutes=summarize(list(representatives.values())),
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Same fixed L2 optimizer as previous models",
                             "Binary metrics exclude FLAT and MISSING; ties predict CALL",
                             "All-asset PnL includes simultaneous opportunities",
                             "Representative selection is alphabetical, not production ranking",
                             "Descriptive reused development data; no significance or promotion"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    rows=collect(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    report=run(rows,start=FRONTERA,end=CORTE_DESARROLLO)
    if (len(rows)!=20654 or report["overall"]["opportunities"]!=20279
        or report["overall"]["outcomes"]!={"CALL":10001,"PUT":9999,"FLAT":270,"MISSING":9}
        or [f["training_count"] for f in report["folds"]]!=[366,7396,14422]
        or report["representative_minutes"]["opportunities"]!=4117):
        raise ValueError("DEVELOPMENT_FAMILY_RECONCILIATION_FAILED")
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
