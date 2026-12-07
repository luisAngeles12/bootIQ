"""Offline exploratory logistic baseline; no broker, no production memory."""
import argparse
import csv
import json
import math
from collections import defaultdict
from auditar_geometria_m1 import FEATURES, features, load_candles
from auditoria_causal_m1 import preparar_registros
from diagnosticar_walk_forward_m1 import auc

MIN_TRAIN = 100
L2 = 0.1
STEPS = 150
RATE = 0.1


def sigmoid(z):
    return 1 / (1 + math.exp(-max(-35, min(35, z))))


def fit(history):
    n = len(history)
    d = len(FEATURES)
    means = [sum(x[j] for x,y in history)/n for j in range(d)]
    scales = [math.sqrt(sum((x[j]-means[j])**2 for x,y in history)/n) or 1.0
              for j in range(d)]
    def transform(x):
        return [1.0] + [max(-8.0,min(8.0,(v-m)/s))
                        for v,m,s in zip(x,means,scales)]
    train = [(transform(x),y) for x,y in history]
    w = [0.0]*(d+1)
    for _ in range(STEPS):
        g = [0.0]*(d+1)
        for x,y in train:
            error = sigmoid(sum(a*b for a,b in zip(w,x)))-y
            for j,v in enumerate(x):
                g[j] += error*v
        w = [v-RATE*(g[j]/n+(L2*v if j else 0)) for j,v in enumerate(w)]
    return lambda x: sigmoid(sum(a*b for a,b in zip(w,transform(x))))


def evaluate(rows,candles):
    rows = list(rows)
    events = preparar_registros(rows)
    index = {(int(r["fecha_senal"]),r["activo"].strip().upper()):r for r in rows}
    samples = []
    for t,asset,available,label in events:
        r = index[t,asset]
        if r["calidad_mercado"].strip().upper() not in {"NORMAL","LIMPIO"}:
            continue
        if label not in {"WIN","LOSS"}:
            raise ValueError("INVALID_BINARY_LABEL")
        x = features(candles,asset,t,r["direccion"].strip().upper())
        if x is None or any(x[k] is None or not math.isfinite(x[k]) for k in FEATURES):
            continue
        samples.append((t,asset,available,tuple(x[k] for k in FEATURES),int(label=="WIN")))
    days = defaultdict(list)
    for s in samples:
        days[s[0]//86400].append(s)
    output = []
    for day, batch in sorted(days.items()):
        cutoff = day*86400
        history = [(x,y) for t,a,available,x,y in samples if available < cutoff]
        if len(history) < MIN_TRAIN or len({y for x,y in history}) < 2:
            continue
        predict = fit(history)
        base = (sum(y for x,y in history)+1)/(len(history)+2)
        for t,a,available,x,y in batch:
            output.append(dict(t=t,asset=a,p=predict(x),base=base,y=y,
                               train_n=len(history),cutoff=cutoff))
    return output, len(samples)


def metrics(rows,key):
    n = len(rows)
    if not n:
        return {"n":0}
    pairs = [(r[key],r["y"]) for r in rows]
    return {"n":n,"auc":auc(pairs),
            "brier":sum((p-y)**2 for p,y in pairs)/n,
            "log_loss":-sum(y*math.log(p)+(1-y)*math.log1p(-p) for p,y in pairs)/n}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",required=True)
    p.add_argument("--candles",required=True)
    args=p.parse_args()
    with open(args.csv,encoding="utf-8-sig",newline="") as f:
        rows,n=evaluate(csv.DictReader(f),load_candles(args.candles))
    print(json.dumps({"research_only":True,"eligible_complete":n,
                      "evaluated":len(rows),"warmup_skipped":n-len(rows),
                      "M5":metrics(rows,"p"),"matched_base":metrics(rows,"base"),
                      "neutral_brier":.25,"neutral_log_loss":math.log(2),
                      "parameters":{"min_train":MIN_TRAIN,"l2":L2,"steps":STEPS,"rate":RATE},
                      "warning":"Exploratory TRAIN only; daily frozen models; no execution parity or independent validation."},
                     indent=2,allow_nan=False))


if __name__=="__main__":
    main()
