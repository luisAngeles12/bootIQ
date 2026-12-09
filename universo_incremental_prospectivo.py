"""Offline matched universe for incremental research, not trading."""
import argparse
import json
from collections import Counter
from auditar_variables_prospectivas import collect as features
from patrones_secuenciales_prospectivos import collect as patterns, PATTERNS
from regimenes_prospectivos import assign, TREND, VOL
from ventanas_prospectivas import folds
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO

def key(r):
    return r["asset"],r["signal_ts"]

def build(candles,*,start,end):
    candles=tuple(candles)
    f=features(candles,start=start,end=end)
    p=patterns(candles,start=start,end=end)
    if list(map(key,f))!=list(map(key,p)) or len(set(map(key,f)))!=len(f):
        raise ValueError("INCREMENTAL_COHORT_MISMATCH")
    g=assign(f)
    contexts={key(r):r for r in g}
    if len(contexts)!=len(g) or not set(contexts)<=set(map(key,f)):
        raise ValueError("INVALID_CONTEXT_KEYS")
    rows=[]
    for a,b in zip(f,p):
        if key(a) not in contexts:
            continue
        c=contexts[key(a)]
        if c["trend"] not in TREND or c["volatility"] not in VOL:
            raise ValueError("INVALID_CONTEXT")
        if any(k not in PATTERNS or v not in ("CALL","PUT") for k,v in b["patterns"].items()):
            raise ValueError("INVALID_PATTERN")
        rows.append(dict(a,context=dict(trend=c["trend"],volatility=c["volatility"]),
                         patterns=dict(b["patterns"])))
    return rows,len(f)

def view(r):
    return dict(asset=r["asset"],signal_ts=r["signal_ts"],features=dict(r["features"]),
                context=dict(r["context"]),patterns=dict(r["patterns"]))

def windows(rows,*,start,end):
    rows=list(rows)
    lookup={key(r):r for r in rows}
    result=[]
    for f in folds(rows,start=start,end=end):
        train=tuple(dict(view(r),outcome=r["outcome"],maturity_ts=r["maturity_ts"]) for r in f.training)
        predict=tuple(view(lookup[key(r)]) for r in f.prediction)
        result.append(dict(start=f.start,end=f.end,training=train,prediction=predict))
    return result

def audit(rows,total,*,start,end):
    rows=list(rows)
    if not rows or total<len(rows):
        raise ValueError("INVALID_INCREMENTAL_UNIVERSE")
    fs=windows(rows,start=start,end=end)
    return dict(status="DEVELOPMENT_ONLY",full_universe=total,matched=len(rows),
                excluded=total-len(rows),outcomes=dict(Counter(r["outcome"] for r in rows)),
                pattern_rows=sum(bool(r["patterns"]) for r in rows),
                folds=[dict(start=f["start"],end=f["end"],training=len(f["training"]),
                    prediction=len(f["prediction"]),latest_training_maturity=max(
                    (r["maturity_ts"] for r in f["training"]),default=None)) for f in fs],
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Classified cohort excludes warmup and gaps",
                             "First prediction day may have no classified training labels",
                             "No model fitted; no profitability inference"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    rows,total=build(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    if (total,len(rows))!=(20654,18974):
        raise ValueError("DEVELOPMENT_INCREMENTAL_MISMATCH")
    print(json.dumps(audit(rows,total,start=FRONTERA,end=CORTE_DESARROLLO),indent=2,allow_nan=False))

if __name__=="__main__":
    main()
