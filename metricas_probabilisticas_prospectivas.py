"""Descriptive probability evaluation; no trading or independent holdout."""
import math
from collections import defaultdict, Counter
from statistics import fmean
from modelos_probabilisticos_prospectivos import MODELS

REFERENCES = ("NEUTRAL",) + MODELS
EPS = 1e-15
BINS = 10


def auc(labels, probabilities):
    pairs=sorted(zip(probabilities,labels))
    positives=sum(labels)
    negatives=len(labels)-positives
    if not positives or not negatives:
        return None
    rank_sum=0.0
    i=0
    while i<len(pairs):
        j=i+1
        while j<len(pairs) and pairs[j][0]==pairs[i][0]:
            j+=1
        rank_sum+=(i+1+j)/2*sum(y for _,y in pairs[i:j])
        i=j
    return (rank_sum-positives*(positives+1)/2)/(positives*negatives)


def metrics(labels, probabilities):
    labels,probabilities=tuple(labels),tuple(probabilities)
    if len(labels)!=len(probabilities) or any(y not in (0,1) for y in labels):
        raise ValueError("INVALID_BINARY_SAMPLE")
    if any(not math.isfinite(p) or not 0<=p<=1 for p in probabilities):
        raise ValueError("INVALID_PROBABILITY")
    n=len(labels)
    if not n:
        return dict(n=0,auc=None,brier=None,log_loss=None,accuracy=None,
                    mean_probability=None,call_rate=None,ece=None,calibration=[])
    clipped=[max(EPS,min(1-EPS,p)) for p in probabilities]
    bins=defaultdict(list)
    for y,p in zip(labels,probabilities):
        bins[min(BINS-1,int(p*BINS))].append((y,p))
    calibration=[]
    for b in range(BINS):
        group=bins[b]
        observed=fmean(y for y,_ in group) if group else None
        predicted=fmean(p for _,p in group) if group else None
        calibration.append(dict(low=b/BINS,high=(b+1)/BINS,n=len(group),
                                mean_probability=predicted,call_rate=observed))
    return dict(n=n,auc=auc(labels,probabilities),
                brier=fmean((p-y)**2 for y,p in zip(labels,probabilities)),
                log_loss=-fmean(y*math.log(p)+(1-y)*math.log1p(-p)
                                for y,p in zip(labels,clipped)),
                accuracy=fmean(int(p>=.5)==y for y,p in zip(labels,probabilities)),
                mean_probability=fmean(probabilities),call_rate=fmean(labels),
                ece=sum(b["n"]*abs(b["mean_probability"]-b["call_rate"])
                        for b in calibration if b["n"])/n,
                calibration=calibration)


def summarize(rows):
    binary=[r for r in rows if r["outcome"] in ("CALL","PUT")]
    labels=[int(r["outcome"]=="CALL") for r in binary]
    result={}
    for name in REFERENCES:
        probs=[.5 if name=="NEUTRAL" else r["probabilities"][name] for r in binary]
        result[name]=metrics(labels,probs)
    base=result["M5"]
    for name in REFERENCES:
        current=result[name]
        current["brier_delta_vs_M5"]=None if not binary else current["brier"]-base["brier"]
        current["log_loss_delta_vs_M5"]=None if not binary else current["log_loss"]-base["log_loss"]
    return dict(opportunities=len(rows),outcomes=dict(Counter(r["outcome"] for r in rows)),
                models=result)


def evaluate(rows):
    rows=list(rows)
    if not rows:
        raise ValueError("EMPTY_PREDICTIONS")
    seen=set()
    folds=defaultdict(list)
    assets=defaultdict(list)
    for r in rows:
        a,t,m,f=r["asset"],r["signal_ts"],r["maturity_ts"],r["fold_start"]
        if not isinstance(a,str) or not a or (a,t) in seen:
            raise ValueError("INVALID_PREDICTION_ID")
        if any(type(v) is not int or v%60 for v in (t,m,f)) or m!=t+60 or f%86400 or not f<=t<f+86400:
            raise ValueError("INVALID_PREDICTION_TIME")
        if r["outcome"] not in ("CALL","PUT","FLAT","MISSING"):
            raise ValueError("INVALID_OUTCOME")
        probs=r["probabilities"]
        if set(probs)!=set(MODELS) or any(not math.isfinite(p) or not 0<=p<=1 for p in probs.values()):
            raise ValueError("INVALID_PROBABILITY")
        seen.add((a,t))
        folds[f].append(r)
        assets[a].append(r)
    return dict(status="DEVELOPMENT_ONLY",overall=summarize(rows),
                by_fold={str(k):summarize(v) for k,v in sorted(folds.items())},
                by_asset={k:summarize(v) for k,v in sorted(assets.items())},
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Binary metrics exclude FLAT and MISSING; counts retained",
                             "Accuracy uses CALL for exact 0.5 ties",
                             "AUC pools correlated asset-minute observations; descriptive only",
                             "ECE uses ten fixed probability bins; no calibration fitting",
                             "No independent validation or profitability claim"])
