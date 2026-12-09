"""Development-only conditional evaluation of existing forecasts."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from math import isfinite
from pathlib import Path
from regimenes_prospectivos import assign, TREND, VOL
from modelos_probabilisticos_prospectivos import MODELS
from metricas_probabilisticas_prospectivas import metrics
from auditar_variables_prospectivas import collect
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from ventanas_prospectivas import folds

REGIMES=tuple(t+":"+v for t in TREND for v in VOL)
REFERENCES=("NEUTRAL","CALL","PUT","PERSISTENCE","REVERSAL")+MODELS


def probability(row,name):
    if name=="NEUTRAL":
        return .5
    if name=="CALL":
        return 1.
    if name=="PUT":
        return 0.
    if name in ("PERSISTENCE","REVERSAL"):
        direction=row["recent_direction"]
        if direction==0:
            return None
        return float((direction>0)==(name=="PERSISTENCE"))
    return row["probabilities"][name]


def summarize(rows):
    binary=[r for r in rows if r["outcome"] in ("CALL","PUT")]
    models={}
    for name in REFERENCES:
        selected=[(r,probability(r,name)) for r in rows]
        active=[(r,p) for r,p in selected if p is not None]
        resolved=[(r,p) for r,p in active if r["outcome"] in ("CALL","PUT")]
        y=[int(r["outcome"]=="CALL") for r,p in resolved]
        p=[p for r,p in resolved]
        wins=sum((v>=.5)==bool(a) for v,a in zip(p,y))
        losses=len(y)-wins
        s=metrics(y,p)
        # Deterministic directions are action references, not calibrated forecasts.
        if name in ("CALL","PUT","PERSISTENCE","REVERSAL"):
            s={k:s[k] for k in ("n","accuracy")}
        s.update(selected=len(active),coverage=len(active)/len(rows) if rows else None,
                 wins=wins,losses=losses,flat=sum(r["outcome"]=="FLAT" for r,p in active),
                 missing=sum(r["outcome"]=="MISSING" for r,p in active),
                 pnl83=(83*wins-100*losses)/100,pnl75=(75*wins-100*losses)/100)
        models[name]=s
    return dict(opportunities=len(rows),binary=len(binary),
                outcomes=dict(Counter(r["outcome"] for r in rows)),models=models)


def groups(rows):
    return {key:summarize([r for r in rows if r["regime"]==key]) for key in REGIMES}


def reconcile(rows,predictions,*,start,end):
    rows=list(rows)
    predictions=list(predictions)
    windows=folds(rows,start=start,end=end)
    expected={(r["asset"],r["signal_ts"]):f.start for f in windows for r in f.prediction}
    source={(r["asset"],r["signal_ts"]):r for r in rows}
    regimes={(r["asset"],r["signal_ts"]):r for r in assign(rows)}
    seen=set()
    matched=[]
    for p in predictions:
        key=(p["asset"],p["signal_ts"])
        if key in seen or key not in expected:
            raise ValueError("INVALID_PREDICTION_ID")
        seen.add(key)
        r=source[key]
        if (p["fold_start"]!=expected[key] or p["maturity_ts"]!=r["maturity_ts"]
            or p["outcome"]!=r["outcome"]):
            raise ValueError("PREDICTION_SOURCE_MISMATCH")
        probs=p["probabilities"]
        if set(probs)!=set(MODELS) or any(isinstance(v,bool) or not isinstance(v,(int,float))
                or not isfinite(v) or not 0<=v<=1 for v in probs.values()):
            raise ValueError("INVALID_PROBABILITY")
        if key in regimes:
            g=regimes[key]
            change=r["features"]["return1"]
            matched.append(dict(p,regime=g["trend"]+":"+g["volatility"],
                                recent_direction=int(change>0)-int(change<0)))
    if seen!=set(expected):
        raise ValueError("PREDICTION_COVERAGE_MISMATCH")
    if not matched:
        raise ValueError("EMPTY_MATCHED_REGIMES")
    matched.sort(key=lambda r:(r["signal_ts"],r["asset"]))
    return matched,len(regimes),len(predictions)


def evaluate(rows,predictions,*,start,end):
    matched,classified_count,prediction_count=reconcile(rows,predictions,start=start,end=end)
    by_fold,by_asset=defaultdict(list),defaultdict(list)
    representatives={}
    for r in matched:
        by_fold[str(r["fold_start"])].append(r)
        by_asset[r["asset"]].append(r)
        representatives.setdefault(r["signal_ts"],r)
    result=groups(matched)
    if sum(s["opportunities"] for s in result.values())!=len(matched):
        raise ValueError("REGIME_COVERAGE_MISMATCH")
    return dict(status="DEVELOPMENT_ONLY",prediction_count=prediction_count,
                classified_count=classified_count,matched_count=len(matched),
                excluded_unclassified=prediction_count-len(matched),
                overall=summarize(matched),regimes=result,
                by_fold={k:groups(v) for k,v in sorted(by_fold.items())},
                by_asset={k:groups(v) for k,v in sorted(by_asset.items())},
                representative_minutes=summarize(list(representatives.values())),
                representative_regimes=groups(list(representatives.values())),
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["No refitting; existing forecast provenance not proven by row reconciliation",
                             "All-asset PnL includes simultaneous opportunities",
                             "Representative chosen alphabetically among classified assets before outcome filtering",
                             "Persistence/reversal abstain on zero previous return",
                             "FLAT assumed neutral; MISSING unresolved",
                             "Three reused development days; no significance or promotion"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    p.add_argument("--predictions",default="walk_forward_desarrollo_v1.json")
    args=p.parse_args()
    raw=Path(args.predictions).read_bytes()
    source=json.loads(raw.decode("utf-8"))
    if (source.get("status")!="DEVELOPMENT_ONLY" or source.get("evaluation_sealed") is not True
        or source.get("authorizes_trades") is not False or source.get("authorizes_learning") is not False
        or source.get("models")!=list(MODELS)):
        raise ValueError("INVALID_FORECAST_REPORT")
    rows=collect(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    report=evaluate(rows,source["predictions"],start=FRONTERA,end=CORTE_DESARROLLO)
    if (len(rows)!=20654 or report["prediction_count"]!=20279
        or report["classified_count"]!=18974 or report["matched_count"]!=18974
        or Counter(p["outcome"] for p in source["predictions"])!={"CALL":10001,"PUT":9999,"FLAT":270,"MISSING":9}):
        raise ValueError("DEVELOPMENT_RECONCILIATION_FAILED")
    report["prediction_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
