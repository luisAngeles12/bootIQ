"""Offline incremental models with a common training cohort."""
import argparse
import json
from collections import Counter
from dataclasses import dataclass
from math import isfinite
from statistics import fmean,pstdev
import numpy as np
from universo_incremental_prospectivo import build,windows,key
from variables_prospectivas import ALL_FEATURE_NAMES
from regimenes_prospectivos import TREND,VOL
from patrones_secuenciales_prospectivos import PATTERNS
from preprocesar_variables_prospectivas import validate_features
from modelos_probabilisticos_prospectivos import logistic,sigmoid,L2
from ejecutar_investigacion_prospectiva import load_development,FRONTERA,CORTE_DESARROLLO

MODELS=("I0","I1","I2","I3","I4","I5")
BASE=tuple(ALL_FEATURE_NAMES)
CONTEXT=tuple("regime:"+t+":"+v for t in TREND for v in VOL)
PATTERN=tuple("pattern:"+p for p in PATTERNS)
SCHEMAS={"I0":(),"I1":(),"I2":BASE,"I3":BASE+CONTEXT,
         "I4":BASE+PATTERN,"I5":BASE+CONTEXT+PATTERN}

def encode(r):
    validate_features(r["features"])
    c=r["context"]
    if c["trend"] not in TREND or c["volatility"] not in VOL:
        raise ValueError("INVALID_CONTEXT")
    p=r["patterns"]
    if any(k not in PATTERNS or d not in ("CALL","PUT") for k,d in p.items()):
        raise ValueError("INVALID_PATTERN")
    active="regime:"+c["trend"]+":"+c["volatility"]
    return dict(r["features"],**{k:float(k==active) for k in CONTEXT},
                **{"pattern:"+k:float(k in p) for k in PATTERNS})

@dataclass(frozen=True)
class Model:
    name:str
    names:tuple
    means:tuple
    scales:tuple
    coefficients:tuple
    prior:float
    iterations:int
    gradient_norm:float
    training_count:int

    def predict(self,r):
        f=encode(r)
        if self.name in ("I0","I1"):
            return self.prior
        x=(1.,)+tuple((f[k]-a)/s for k,a,s in zip(self.names,self.means,self.scales))
        z=float(np.dot(self.coefficients,x))
        if not isfinite(z):
            raise ValueError("NONFINITE_LOGIT")
        return float(sigmoid(z))

def fit(rows,*,cutoff,name):
    if name not in SCHEMAS:
        raise ValueError("INVALID_MODEL")
    rows=tuple(rows)
    if len(rows)<2:
        raise ValueError("INSUFFICIENT_TRAINING")
    if any(r["maturity_ts"]>=cutoff or r["maturity_ts"]!=r["signal_ts"]+60
           or r["outcome"] not in ("CALL","PUT") for r in rows):
        raise ValueError("INVALID_TRAINING_ROW")
    if len(set(map(key,rows)))!=len(rows):
        raise ValueError("DUPLICATE_TRAINING_ROW")
    fs=[encode(r) for r in rows]
    y=np.asarray([r["outcome"]=="CALL" for r in rows],dtype=float)
    prior=(float(y.sum())+1)/(len(y)+2)
    if name in ("I0","I1"):
        return Model(name,(),(),(),(),.5 if name=="I0" else prior,0,0.,len(y))
    if not y.any() or y.all():
        raise ValueError("TRAINING_SINGLE_CLASS")
    names,means,scales=[],[],[]
    for k in SCHEMAS[name]:
        values=[f[k] for f in fs]
        sd=pstdev(values)
        if sd:
            names.append(k)
            means.append(fmean(values))
            scales.append(sd)
    x=np.asarray([(1.,)+tuple((f[k]-a)/s for k,a,s in zip(names,means,scales)) for f in fs])
    w,it,norm=logistic(x,y)
    return Model(name,tuple(names),tuple(means),tuple(scales),w,prior,it,norm,len(y))

def run(rows,*,start,end):
    rows=list(rows)
    predictions=[]
    diagnostics=[]
    for f in windows(rows,start=start,end=end):
        training=f["training"]
        d=dict(start=f["start"],end=f["end"],training=len(training),prediction=len(f["prediction"]))
        if not training:
            diagnostics.append(dict(d,status="NO_TRAINING",models={}))
            continue
        models={n:fit(training,cutoff=f["start"],name=n) for n in MODELS}
        diagnostics.append(dict(d,status="PREDICTED",models={n:dict(names=m.names,
            iterations=m.iterations,gradient_norm=m.gradient_norm,training_count=m.training_count)
            for n,m in models.items()}))
        for r in f["prediction"]:
            probs={n:m.predict(r) for n,m in models.items()}
            if any(not isfinite(v) or not 0<=v<=1 for v in probs.values()):
                raise ValueError("INVALID_PROBABILITY")
            predictions.append(dict(asset=r["asset"],signal_ts=r["signal_ts"],
                fold_start=f["start"],probabilities=probs))
    labels={key(r):r for r in rows}
    for r in predictions:
        source=labels[key(r)]
        r.update(outcome=source["outcome"],maturity_ts=source["maturity_ts"])
    return dict(status="DEVELOPMENT_ONLY",models=list(MODELS),folds=diagnostics,
                predictions=predictions,outcomes=dict(Counter(r["outcome"] for r in predictions)),
                l2=L2,evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Pattern presence only, not duplicated directional information",
                             "Joint regime one-hot encoding; all nonconstant columns standardized",
                             "No-training windows excluded for every model",
                             "Two reused development prediction days; no promotion"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    rows,total=build(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    r=run(rows,start=FRONTERA,end=CORTE_DESARROLLO)
    if (total,len(rows),len(r["predictions"]))!=(20654,18974,12307) or [f["training"] for f in r["folds"]]!=[0,6566,13354]:
        raise ValueError("DEVELOPMENT_INCREMENTAL_MISMATCH")
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
