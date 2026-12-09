"""Offline pattern definitions; no production signals or parameter fitting."""
import argparse
import json
from collections import Counter, defaultdict
from motor_causal_prospectivo import replay
from variables_prospectivas import validate_history
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from evaluar_validacion_independiente import day_utc

PATTERNS=("REJECTION_CONFIRM","BREAKOUT_CONFIRM","FALSE_BREAKOUT","EXHAUSTION_RECOVERY")
WARMUP=30


def patterns(o):
    h=validate_history(o)
    if len(h)<WARMUP:
        raise ValueError("INSUFFICIENT_PATTERN_HISTORY")
    a,b=h[-2:]
    prior=h[-22:-2]
    upper=max(c.high for c in prior)
    lower=min(c.low for c in prior)
    span=a.high-a.low
    result={}
    if span>0:
        lower_wick=(min(a.open,a.close)-a.low)/span
        upper_wick=(a.high-max(a.open,a.close))/span
        if lower_wick>=.5 and b.close>a.high:
            result["REJECTION_CONFIRM"]="CALL"
        elif upper_wick>=.5 and b.close<a.low:
            result["REJECTION_CONFIRM"]="PUT"
    if upper>lower:
        if a.close>upper and b.close>a.close:
            result["BREAKOUT_CONFIRM"]="CALL"
        elif a.close<lower and b.close<a.close:
            result["BREAKOUT_CONFIRM"]="PUT"
        if a.close>upper and lower<=b.close<=upper:
            result["FALSE_BREAKOUT"]="PUT"
        elif a.close<lower and lower<=b.close<=upper:
            result["FALSE_BREAKOUT"]="CALL"
    closes=[c.close for c in h[-6:]]
    changes=[y-x for x,y in zip(closes,closes[1:])]
    if all(x<0 for x in changes[:4]) and changes[-1]>0:
        result["EXHAUSTION_RECOVERY"]="CALL"
    elif all(x>0 for x in changes[:4]) and changes[-1]<0:
        result["EXHAUSTION_RECOVERY"]="PUT"
    return result


def collect(candles,*,start,end):
    rows=[]
    def observer(opportunities,matured):
        for o in opportunities:
            rows.append(dict(asset=o.asset,signal_ts=o.signal_ts,
                             patterns=patterns(o)))
        return None
    r=replay(candles,observer,start=start,end=end,warmup=WARMUP)
    if tuple((x["asset"],x["signal_ts"]) for x in rows)!=r["eligible"]:
        raise ValueError("PATTERN_COHORT_MISMATCH")
    return rows


def summarize(rows):
    counts={k:dict(CALL=0,PUT=0) for k in PATTERNS}
    overlap=Counter()
    conflict=0
    for r in rows:
        p=r["patterns"]
        for k,d in p.items():
            counts[k][d]+=1
        overlap[str(len(p))]+=1
        conflict+=len(set(p.values()))>1
    return dict(opportunities=len(rows),counts=counts,overlap=dict(overlap),
                any_pattern=sum(bool(r["patterns"]) for r in rows),
                opposing_directions=conflict)


def audit(rows):
    rows=list(rows)
    if not rows:
        raise ValueError("EMPTY_PATTERN_UNIVERSE")
    by_asset,by_day=defaultdict(list),defaultdict(list)
    for r in rows:
        by_asset[r["asset"]].append(r)
        by_day[day_utc(r["signal_ts"])].append(r)
    return dict(status="DEVELOPMENT_ONLY",overall=summarize(rows),
                by_asset={k:summarize(v) for k,v in sorted(by_asset.items())},
                by_day={k:summarize(v) for k,v in sorted(by_day.items())},
                parameters=dict(warmup=WARMUP,prior_envelope=20,rejection_wick_fraction=.5,
                                exhaustion_returns=4),
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Patterns are experimental OHLC proxies, not validated market structures",
                             "No outcome analysis or trade selection in this module",
                             "Overlapping patterns and simultaneous assets are retained"])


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
