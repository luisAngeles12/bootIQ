"""Offline descriptive conditional dependence on development V1."""
import argparse
import json
from collections import defaultdict, Counter, deque
from statistics import fmean
from ejecutar_investigacion_prospectiva import load_development
from evaluar_validacion_independiente import day_utc
from auditar_dependencia_temporal import sign

HISTORY=120
VOL_WINDOW=14
RANGE_WINDOW=14
FAMILIES={"volatility":("LOW","MID","HIGH"),
          "range":("CONTRACTION","NORMAL","EXPANSION"),
          "streak":("1","2","3","4+"),
          "direction":("UP","DOWN")}


def quantiles(values):
    ordered=sorted(values)
    if not ordered:
        raise ValueError("EMPTY_HISTORY")
    return ordered[(len(ordered)-1)//3],ordered[2*(len(ordered)-1)//3]


def contexts(candles):
    groups=defaultdict(list)
    for c in candles:
        groups[c.asset].append(c)
    output=[]
    for asset,items in sorted(groups.items()):
        items=sorted(items,key=lambda c:c.opened)
        previous=None
        returns=deque(maxlen=VOL_WINDOW)
        ranges=deque(maxlen=RANGE_WINDOW)
        volatility=deque(maxlen=HISTORY)
        direction=None
        streak=0
        pending=None
        for c in items:
            if previous is not None and c.opened<=previous.opened:
                raise ValueError("DUPLICATE_CANDLE")
            contiguous=previous is not None and c.opened==previous.opened+60
            if not contiguous:
                returns.clear()
                ranges.clear()
                volatility.clear()
                direction=None
                streak=0
                if pending is not None:
                    output.append(dict(pending,outcome="MISSING"))
                pending=None
            if contiguous:
                change=c.close/previous.close-1
                current=sign(change)
                if pending is not None:
                    output.append(dict(pending,outcome=current))
                pending=None
                returns.append(abs(change))
                if current=="FLAT":
                    direction=None
                    streak=0
                else:
                    streak=streak+1 if current==direction else 1
                    direction=current
                if len(returns)==VOL_WINDOW:
                    vol=fmean(returns)
                    if len(volatility)==HISTORY and len(ranges)==RANGE_WINDOW and direction:
                        lo,hi=quantiles(volatility)
                        v="LOW" if vol<lo else "HIGH" if vol>hi else "MID"
                        span=(c.high-c.low)/c.close
                        prior=fmean(ranges)
                        ratio=span/prior if prior else None
                        r="NORMAL" if ratio is None else "CONTRACTION" if ratio<.75 else "EXPANSION" if ratio>1.5 else "NORMAL"
                        pending=dict(asset=asset,signal_ts=c.opened+60,
                                     direction=direction,volatility=v,range=r,
                                     streak=str(streak) if streak<4 else "4+",
                                     volatility_value=vol,volatility_low=lo,
                                     volatility_high=hi,range_ratio=ratio)
                    volatility.append(vol)
            ranges.append((c.high-c.low)/c.close)
            previous=c
        if pending is not None:
            output.append(dict(pending,outcome="MISSING"))
    return sorted(output,key=lambda r:(r["signal_ts"],r["asset"]))


def summarize(rows):
    counts=Counter("MISSING" if r["outcome"]=="MISSING" else
                   "FLAT" if r["outcome"]=="FLAT" else
                   "SAME" if r["outcome"]==r["direction"] else "OPPOSITE" for r in rows)
    n=counts["SAME"]+counts["OPPOSITE"]
    return dict(opportunities=len(rows),binary=n,same=counts["SAME"],
                opposite=counts["OPPOSITE"],flat=counts["FLAT"],missing=counts["MISSING"],
                persistence=counts["SAME"]/n if n else None,
                reversal=counts["OPPOSITE"]/n if n else None)


def family_report(rows):
    result={}
    for family,levels in FAMILIES.items():
        result[family]={level:summarize([r for r in rows if r[family]==level])
                        for level in levels}
        if sum(s["opportunities"] for s in result[family].values())!=len(rows):
            raise ValueError("FAMILY_COVERAGE_MISMATCH")
    return result


def audit(candles):
    rows=contexts(candles)
    if not rows:
        raise ValueError("EMPTY_CONTEXTS")
    assets=sorted({r["asset"] for r in rows})
    days=sorted({day_utc(r["signal_ts"]) for r in rows})
    return dict(status="DEVELOPMENT_ONLY",overall=summarize(rows),
                families=family_report(rows),
                by_asset={a:family_report([r for r in rows if r["asset"]==a]) for a in assets},
                by_day={d:family_report([r for r in rows if day_utc(r["signal_ts"])==d]) for d in days},
                parameters=dict(history=HISTORY,volatility_window=VOL_WINDOW,
                                range_window=RANGE_WINDOW,range_low=.75,range_high=1.5),
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Descriptive overlapping asset-minute observations",
                             "Volatility is mean absolute close-to-close return",
                             "Missing labels include terminal and gap boundaries",
                             "No significance test or multiple-comparison correction yet",
                             "No executable profitability or candidate promotion"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=parser.parse_args()
    print(json.dumps(audit(load_development(args.source)),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
