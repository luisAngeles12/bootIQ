"""Descriptive temporal dependence on frozen development V1 only."""
import argparse
import json
from collections import Counter, defaultdict
from statistics import fmean, pstdev
from ejecutar_investigacion_prospectiva import load_development
from evaluar_validacion_independiente import day_utc

LAGS=(1,2,3,5,10,20)


def segments(candles):
    groups=defaultdict(list)
    for c in candles:
        groups[c.asset].append(c)
    result=[]
    for asset,items in sorted(groups.items()):
        run=[]
        previous=None
        for c in sorted(items,key=lambda x:x.opened):
            if previous is not None:
                if c.opened<=previous.opened:
                    raise ValueError("DUPLICATE_CANDLE")
                if c.opened==previous.opened+60:
                    run.append((c.opened+60,c.close/previous.close-1))
                elif run:
                    result.append((asset,tuple(run)))
                    run=[]
            previous=c
        if run:
            result.append((asset,tuple(run)))
    return result


def pearson(pairs):
    if len(pairs)<2:
        return None
    x,y=zip(*pairs)
    sx,sy=pstdev(x),pstdev(y)
    if not sx or not sy:
        return None
    mx,my=fmean(x),fmean(y)
    return max(-1.,min(1.,fmean(((a-mx)/sx)*((b-my)/sy) for a,b in pairs)))


def sign(x):
    return "UP" if x>0 else "DOWN" if x<0 else "FLAT"


def summarize(runs):
    values=[v for run in runs for _,v in run]
    lags={}
    for lag in LAGS:
        pairs=[(run[i-lag][1],run[i][1]) for run in runs for i in range(lag,len(run))]
        transitions=Counter((sign(a),sign(b)) for a,b in pairs)
        same=transitions["UP","UP"]+transitions["DOWN","DOWN"]
        opposite=transitions["UP","DOWN"]+transitions["DOWN","UP"]
        n=same+opposite
        lags[str(lag)]=dict(pairs=len(pairs),pearson=pearson(pairs),
                            binary_pairs=n,same=same,opposite=opposite,
                            persistence=same/n if n else None,
                            transitions={a+"_"+b:v for (a,b),v in sorted(transitions.items())})
    streaks=Counter()
    for run in runs:
        last=None
        length=0
        for _,v in run:
            s=sign(v)
            if s!=last:
                if length and last!="FLAT":
                    streaks[last,length]+=1
                last,length=s,0
            length+=1
        if length and last!="FLAT":
            streaks[last,length]+=1
    return dict(returns=len(values),segments=len(runs),
                directions=dict(Counter(sign(v) for v in values)),
                mean_return=fmean(values) if values else None,
                lags=lags,streaks={s:{str(n):count for (d,n),count in sorted(streaks.items()) if d==s}
                                  for s in ("UP","DOWN")})


def audit(candles):
    runs=segments(candles)
    if not runs:
        raise ValueError("EMPTY_CONTIGUOUS_RETURNS")
    assets=defaultdict(list)
    days=defaultdict(list)
    for a,run in runs:
        assets[a].append(run)
        # Split at UTC close-date boundaries for within-day diagnostics.
        current=[]
        previous_day=None
        for t,v in run:
            day=day_utc(t)
            if current and day!=previous_day:
                days[previous_day].append(tuple(current))
                current=[]
            current.append((t,v))
            previous_day=day
        if current:
            days[previous_day].append(tuple(current))
    overall=summarize([run for _,run in runs])
    by_asset={a:summarize(rs) for a,rs in sorted(assets.items())}
    by_day={d:summarize(rs) for d,rs in sorted(days.items())}
    if sum(r["returns"] for r in by_asset.values())!=overall["returns"] or sum(r["returns"] for r in by_day.values())!=overall["returns"]:
        raise ValueError("RETURN_COVERAGE_MISMATCH")
    return dict(status="DEVELOPMENT_ONLY",overall=overall,by_asset=by_asset,by_day=by_day,
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Descriptive correlations, not significance tests",
                             "Pooled returns may mix asset-specific distributions",
                             "Streaks truncated at gaps and sample boundaries",
                             "No inference of executable profitability or model promotion"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    candles=load_development(args.source)
    print(json.dumps(audit(candles),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
