"""Development-only matched ablation and descriptive economic evaluation."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter,defaultdict
from math import isfinite
from modelos_incrementales_prospectivos import MODELS
from universo_incremental_prospectivo import build,windows,key
from ejecutar_investigacion_prospectiva import load_development,FRONTERA,CORTE_DESARROLLO
from auditar_selectores_prospectivos import select
from metricas_probabilisticas_prospectivas import metrics
from evaluar_confianza_prospectiva import THRESHOLDS
from evaluar_patrones_secuenciales import stats

PAIRS=(("I0","I2"),("I1","I2"),("I2","I3"),("I2","I4"),("I2","I5"),("I3","I5"),("I4","I5"))

def reconcile(source,rows,*,start,end):
    if (source.get("status")!="DEVELOPMENT_ONLY" or source.get("models")!=list(MODELS)
        or source.get("evaluation_sealed") is not True or source.get("authorizes_trades") is not False
        or source.get("authorizes_learning") is not False):
        raise ValueError("INVALID_REPORT")
    rows=list(rows)
    fs=windows(rows,start=start,end=end)
    expected={key(r):f["start"] for f in fs if f["training"] for r in f["prediction"]}
    labels={key(r):r for r in rows}
    seen=set()
    result=[]
    for r in source["predictions"]:
        k=key(r)
        if k in seen or k not in expected or r["fold_start"]!=expected[k]:
            raise ValueError("PREDICTION_ID_MISMATCH")
        a=labels[k]
        if r["outcome"]!=a["outcome"] or r["maturity_ts"]!=a["maturity_ts"]:
            raise ValueError("LABEL_MISMATCH")
        p=r["probabilities"]
        if set(p)!=set(MODELS) or any(type(v) not in (int,float) or not isfinite(v) or not 0<=v<=1 for v in p.values()) or p["I0"]!=.5:
            raise ValueError("INVALID_PROBABILITY")
        seen.add(k)
        result.append(r)
    if seen!=set(expected):
        raise ValueError("INCOMPLETE_PREDICTIONS")
    return sorted(result,key=lambda r:(r["signal_ts"],r["asset"]))

def probability_report(rows):
    binary=[r for r in rows if r["outcome"] in ("CALL","PUT")]
    y=[int(r["outcome"]=="CALL") for r in binary]
    models={n:metrics(y,[r["probabilities"][n] for r in binary]) for n in MODELS}
    pairs={}
    for a,b in PAIRS:
        pairs[a+"->"+b]={k:models[b][k]-models[a][k] if models[a][k] is not None and models[b][k] is not None else None
                         for k in ("auc","brier","log_loss","accuracy","ece")}
    return dict(opportunities=len(rows),outcomes=dict(Counter(r["outcome"] for r in rows)),models=models,deltas=pairs)

def economic(rows):
    result={}
    for n in MODELS:
        levels={}
        for pct in THRESHOLDS:
            chosen=[]
            for r in rows:
                p=r["probabilities"][n]
                if max(p,1-p)>=pct/100:
                    chosen.append(("CALL" if p>=.5 else "PUT",r["outcome"]))
            s=stats(chosen,len(rows))
            s["binary_coverage"]=s["n"]/len(rows) if rows else None
            s["pnl83_flat_loss"]=s["pnl83"]-s["flat"]
            levels[str(pct)]=s
        result[n]=levels
    return result

def group(rows):
    return dict(probability=probability_report(rows),economic=economic(rows))

def audit(rows):
    rows=list(rows)
    selectors=select(rows)
    result={}
    for name,rs in {"ALL_ASSETS":rows,**selectors}.items():
        days,assets=defaultdict(list),defaultdict(list)
        for r in rs:
            days[str(r["fold_start"])].append(r)
            assets[r["asset"]].append(r)
        result[name]=dict(overall=group(rs),by_fold={k:group(v) for k,v in sorted(days.items())},
                          by_asset={k:group(v) for k,v in sorted(assets.items())})
    return dict(status="DEVELOPMENT_ONLY",universes=result,evaluation_sealed=True,
                authorizes_trades=False,authorizes_learning=False,
                limitations=["Paired probability differences on identical binary rows; no significance inference",
                             "Selectors choose before confidence filtering; no score ranking",
                             "All-assets economic results include simultaneous observations",
                             "FLAT zero in primary PnL, MISSING unresolved",
                             "Two reused development days; no candidate promotion"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    p.add_argument("--input",default="modelos_incrementales_v1.json")
    args=p.parse_args()
    raw=Path(args.input).read_bytes()
    source=json.loads(raw.decode("utf-8-sig"))
    rows,total=build(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    matched=reconcile(source,rows,start=FRONTERA,end=CORTE_DESARROLLO)
    if (total,len(rows),len(matched))!=(20654,18974,12307) or Counter(r["outcome"] for r in matched)!={"PUT":6071,"CALL":6063,"FLAT":166,"MISSING":7}:
        raise ValueError("DEVELOPMENT_COHORT_MISMATCH")
    report=audit(matched)
    report["prediction_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(report,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
