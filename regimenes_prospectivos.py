"""Experimental regimes, never production market classifications."""
import argparse
import json
from collections import Counter, defaultdict, deque
from preprocesar_variables_prospectivas import validate_features
from auditar_variables_prospectivas import collect
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from evaluar_validacion_independiente import day_utc

HISTORY=120
TREND=("TREND_UP","TREND_DOWN","LATERAL","TRANSITION")
VOL=("COMPRESSION","NORMAL","EXPANSION")
TREND_LOW=.25
TREND_HIGH=.60


def classify(features, prior):
    validate_features(features)
    if len(prior)!=HISTORY:
        raise ValueError("INSUFFICIENT_REGIME_HISTORY")
    e=features["efficiency10"]
    if not -1<=e<=1:
        raise ValueError("INVALID_EFFICIENCY")
    trend=("TREND_UP" if e>=TREND_HIGH else "TREND_DOWN" if e<=-TREND_HIGH
           else "LATERAL" if abs(e)<=TREND_LOW else "TRANSITION")
    ordered=sorted(prior)
    lo,hi=ordered[(HISTORY-1)//3],ordered[2*(HISTORY-1)//3]
    v=features["atr5_to_atr14"]
    vol="COMPRESSION" if v<lo else "EXPANSION" if v>hi else "NORMAL"
    return dict(trend=trend,volatility=vol,low=lo,high=hi)


def assign(rows):
    history=defaultdict(lambda:deque(maxlen=HISTORY))
    previous={}
    result=[]
    seen=set()
    for r in sorted(rows,key=lambda x:(x["signal_ts"],x["asset"])):
        a,t=r["asset"],r["signal_ts"]
        if not isinstance(a,str) or not a or type(t) is not int or t%60 or (a,t) in seen:
            raise ValueError("INVALID_REGIME_ID")
        seen.add((a,t))
        f=r["features"]
        validate_features(f)
        h=history[a]
        if previous.get(a)!=t-60:
            h.clear()
        if len(h)==HISTORY:
            result.append(dict(asset=a,signal_ts=t,**classify(f,h)))
        h.append(f["atr5_to_atr14"])
        previous[a]=t
    return result


def audit(rows):
    rows=list(rows)
    if not rows:
        raise ValueError("EMPTY_UNIVERSE")
    assigned=assign(rows)
    groups=defaultdict(list)
    for r in assigned:
        groups[r["asset"]].append(r)
    transitions=Counter()
    for rs in groups.values():
        for a,b in zip(rs,rs[1:]):
            if b["signal_ts"]==a["signal_ts"]+60:
                transitions[a["trend"]+"->"+b["trend"]]+=1
    def counts(rs):
        return dict(n=len(rs),trend={k:sum(r["trend"]==k for r in rs) for k in TREND},
                    volatility={k:sum(r["volatility"]==k for r in rs) for k in VOL},
                    joint={t+":"+v:sum(r["trend"]==t and r["volatility"]==v for r in rs)
                           for t in TREND for v in VOL})
    days=defaultdict(list)
    for r in assigned:
        days[day_utc(r["signal_ts"])].append(r)
    return dict(status="DEVELOPMENT_ONLY",opportunities=len(rows),classified=len(assigned),
                warmup_excluded=len(rows)-len(assigned),overall=counts(assigned),
                by_asset={a:counts(rs) for a,rs in sorted(groups.items())},
                by_day={d:counts(rs) for d,rs in sorted(days.items())},
                trend_transitions=dict(sorted(transitions.items())),
                parameters=dict(history=HISTORY,trend_low=TREND_LOW,trend_high=TREND_HIGH),
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Volatility regimes are relative ATR-ratio proxies, not literal chart patterns",
                             "Thresholds exploratory, not fitted to outcomes",
                             "No predictive or economic inference in this classification audit",
                             "Production classifications and vetoes unchanged"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    rows=collect(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    if len(rows)!=20654:
        raise ValueError("DEVELOPMENT_COHORT_MISMATCH")
    print(json.dumps(audit(rows),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
