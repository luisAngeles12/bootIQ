"""Descriptive audit of frozen development V1; no fitting or trading."""
import argparse
import json
from collections import Counter, defaultdict
from itertools import combinations
from math import isfinite, sqrt
from statistics import fmean, pstdev
from motor_causal_prospectivo import replay
from variables_prospectivas import extract, ALL_FEATURE_NAMES
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from evaluar_validacion_independiente import day_utc


def collect(candles, *, start, end):
    candles = tuple(candles)
    features = {}
    def observe(opportunities, matured):
        for o in opportunities:
            key = (o.asset, o.signal_ts)
            if key in features:
                raise ValueError("DUPLICATE_FEATURE_ROW")
            f = extract(o)
            if tuple(f) != ALL_FEATURE_NAMES or not all(isfinite(v) for v in f.values()):
                raise ValueError("INVALID_FEATURE_ROW")
            features[key] = f
        return None
    report = replay(candles, observe, start=start, end=end, warmup=30)
    if tuple(features) != report["eligible"] or report["decisions"]:
        raise ValueError("FEATURE_UNIVERSE_MISMATCH")
    # Labels are reconstructed only after the entire feature replay.
    prices = {(c.asset,c.opened):c.close for c in candles if c.opened+60<end}
    rows = []
    for (asset,t),f in features.items():
        entry = prices[(asset,t-60)]
        target = prices.get((asset,t))
        outcome = ("MISSING" if target is None else "CALL" if target>entry
                   else "PUT" if target<entry else "FLAT")
        rows.append(dict(asset=asset,signal_ts=t,maturity_ts=t+60,
                         features=f,outcome=outcome))
    return rows


def describe(values):
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    return dict(n=n, minimum=ordered[0], maximum=ordered[-1],
                mean=fmean(ordered), std=pstdev(ordered),
                p01=ordered[int(.01*(n-1))], median=ordered[int(.5*(n-1))],
                p99=ordered[int(.99*(n-1))],
                zero_count=sum(v==0 for v in ordered),
                constant=ordered[0]==ordered[-1])


def audit(rows):
    if not rows:
        raise ValueError("EMPTY_FEATURE_UNIVERSE")
    columns = {k:[r["features"][k] for r in rows] for k in ALL_FEATURE_NAMES}
    stats = {k:describe(v) for k,v in columns.items()}
    # Normalize once, then compute Pearson correlations on the same full cohort.
    normalized = {}
    for k,v in columns.items():
        if not stats[k]["constant"]:
            mean,sd=stats[k]["mean"],stats[k]["std"]
            normalized[k]=[(x-mean)/sd for x in v]
    high = []
    tested = 0
    for a,b in combinations(normalized,2):
        corr=max(-1.0,min(1.0,fmean(x*y for x,y in zip(normalized[a],normalized[b]))))
        tested+=1
        if abs(corr)>=.95:
            high.append(dict(a=a,b=b,pearson=corr))
    groups = {"asset":defaultdict(list),"day":defaultdict(list)}
    for r in rows:
        groups["asset"][r["asset"]].append(r)
        groups["day"][day_utc(r["signal_ts"])].append(r)
    return dict(status="DEVELOPMENT_ONLY", opportunities=len(rows),
                feature_count=len(columns), feature_values=len(rows)*len(columns),
                outcomes=dict(Counter(r["outcome"] for r in rows)),
                feature_stats=stats, constant_features=[k for k,s in stats.items() if s["constant"]],
                correlation_pairs_tested=tested, correlation_threshold=.95,
                high_correlations=sorted(high,key=lambda r:(-abs(r["pearson"]),r["a"],r["b"])),
                groups={kind:{name:dict(n=len(rs),outcomes=dict(Counter(r["outcome"] for r in rs)),
                    features={k:describe([r["features"][k] for r in rs]) for k in ALL_FEATURE_NAMES})
                    for name,rs in sorted(g.items())} for kind,g in groups.items()},
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Descriptive development statistics only; no predictive inference",
                             "Correlations do not account for temporal dependence",
                             "No automatic feature removal or selection"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    candles=load_development(args.source)
    rows=collect(candles,start=FRONTERA,end=CORTE_DESARROLLO)
    report=audit(rows)
    if len(candles)!=21070 or report["opportunities"]!=20654 or report["outcomes"].get("MISSING",0)!=9:
        raise ValueError("DEVELOPMENT_V1_RECONCILIATION_FAILED")
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
