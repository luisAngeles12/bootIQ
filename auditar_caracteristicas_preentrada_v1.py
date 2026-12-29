"""Fixed descriptive feature census on consumed development data, not a selector.

Each axis is evaluated separately; no feature combinations, threshold search,
asset selection, or inference. Inputs are closed bars, no target OHLC.
The outcome association is a second step, not part of feature extraction.
"""
import argparse
from collections import Counter,defaultdict
from math import isfinite
from statistics import median
import json
from pathlib import Path
from preparar_ventanas_desarrollo_v1 import FLAGS,KNOWN,verify_pair
from contrastar_rechazo_tercios_m1_v1 import ARCHIVES,load,exclude_overlaps
from cribar_compresion_m1 import ASSETS,proxy_label
from contexto_mercado_fresco import diagnosticar_contexto

AXES={
    "prior_drift":"Sign of last minus first close in first 20 bars",
    "recent_drift":"Sign of final close minus close immediately before last four bars",
    "last_body":"Sign of final closed candle body",
    "range_location":"Position of final close relative to first 20 bars: lower half points +, upper half -, outside or middle neutral",
    "wick_imbalance":"Sign of final lower wick minus upper wick",
    "approach_reversal":"Three consecutive close-to-close moves then opposite final close-to-close move; direction of final move, otherwise neutral",
}
RULE=dict(axes=AXES,prior_bars=20,recent_bars=4,volatility_bins=["LOW_LT_0_5","NORMAL_0_5_TO_2","HIGH_GT_2","UNDEFINED"],
          location_bins=["BELOW","LOWER_HALF","MIDPOINT","UPPER_HALF","ABOVE","UNDEFINED"],
          strict_receipt_for_intravela=True,scope="ALL_CONTIGUOUS_WINDOWS_NO_TRADE_SELECTION",
          simultaneous_assets_allowed=True,aggregation="MARGINAL_AXES_ONLY_NO_COMBINATIONS",
          flat_unverified_retained=True,independent=False)

LABELS=("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")

def sign(v):return int(v>0)-int(v<0)

def features(h,minute):
    if type(minute) is not int or minute%60 or len(h)!=24:raise ValueError("INVALID_WINDOW")
    for i,b in enumerate(h):
        if (b["from"]!=minute-(24-i)*60 or b["end"]!=b["from"]+60 or
            any(type(b[k]) not in (int,float) or not isfinite(b[k]) or b[k]<=0 for k in ("open","close","low","high")) or
            not b["low"]<=min(b["open"],b["close"])<=max(b["open"],b["close"])<=b["high"]):
            raise ValueError("INVALID_CAUSAL_OHLC")
    prior=h[:20];last=h[-1];cl=last["close"];lo=min(b["low"] for b in prior);hi=max(b["high"] for b in prior)
    if hi==lo:location="UNDEFINED"
    elif cl<lo:location="BELOW"
    elif cl>hi:location="ABOVE"
    elif (cl-lo)<(hi-cl):location="LOWER_HALF"
    elif (cl-lo)>(hi-cl):location="UPPER_HALF"
    else:location="MIDPOINT"
    scale=median(b["high"]-b["low"] for b in prior);span=last["high"]-last["low"]
    vol="UNDEFINED" if scale<=0 else "LOW_LT_0_5" if span<.5*scale else "HIGH_GT_2" if span>2*scale else "NORMAL_0_5_TO_2"
    changes=[sign(b["close"]-a["close"]) for a,b in zip(h[-5:-1],h[-4:])]
    reversal=changes[-1] if changes[0]!=0 and changes[:3]==[changes[0]]*3 and changes[-1]==-changes[0] else 0
    scores=dict(prior_drift=sign(prior[-1]["close"]-prior[0]["close"]),
                recent_drift=sign(cl-prior[-1]["close"]),
                last_body=sign(cl-last["open"]),
                range_location={"LOWER_HALF":1,"UPPER_HALF":-1}.get(location,0),
                wick_imbalance=sign(min(last["open"],cl)-last["low"]-(last["high"]-max(last["open"],cl))),
                approach_reversal=reversal)
    return dict(scores=scores,location=location,volatility=vol,regime=diagnosticar_contexto(prior)["estado"])

class Census:
    def __init__(self):
        self.n=0;self.excluded=0;self.axes={k:Counter() for k in AXES}
        self.context={k:Counter() for k in ("location","volatility","regime")};self.outcomes=Counter()
    def add(self,f,label):
        if label not in LABELS or set(f["scores"])!=set(AXES):raise ValueError("INVALID_LABEL_OR_AXES")
        self.n+=1;self.outcomes[label]+=1
        for k,s in f["scores"].items():
            if type(s) is not int or s not in (-1,0,1):raise ValueError("INVALID_SCORE")
            self.axes[k][s,label]+=1
        for k,c in self.context.items():c[f[k],label]+=1
    def report(self):
        axes={}
        for k,c in self.axes.items():
            cells={str(s):{label:c[s,label] for label in LABELS} for s in (-1,0,1)}
            active=sum(sum(cells[str(s)].values()) for s in (-1,1))
            aligned=c[1,LABELS[0]]+c[-1,LABELS[1]]
            opposite=c[1,LABELS[1]]+c[-1,LABELS[0]]
            # All assigned nonneutral windows in denominator; FLAT/UNVERIFIED kept separately.
            axes[k]=dict(cells=cells,active=active,aligned=aligned,opposite=opposite,
                         flat=c[1,"FLAT"]+c[-1,"FLAT"],unverified=c[1,"UNVERIFIED"]+c[-1,"UNVERIFIED"],
                         aligned_fraction=aligned/active if active else None,
                         directional_balance=(aligned-opposite)/active if active else None)
        return dict(windows=self.n,excluded_receipt=self.excluded,outcomes={k:self.outcomes[k] for k in LABELS},
                    axes=axes,context={k:{name:{label:c[name,label] for label in LABELS}
                           for name in sorted({name for name,label in c})} for k,c in self.context.items()})

def cached(cache):
    seen=set();total=Census();groups={}
    for p in sorted(cache.glob("*.features.json")):
        f,o=verify_pair(p.read_bytes(),p.with_name(p.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(f["manifest_sha256"]);s=Census()
        for row in f["windows"]:
            if not row["strict"]:s.excluded+=1;total.excluded+=1;continue
            v=features(row["history"],row["minute"])
            label=o[(row["asset"],row["minute"],row["sequence"])]["call_label"]
            s.add(v,label);total.add(v,label)
        groups[f["session"]]=s.report()
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    return dict(status="DEVELOPMENT_ONLY",**FLAGS,rule=RULE,sessions=groups,total=total.report())

def historical(sources):
    scopes={k:Census() for k in ("ALL","EXISTING_FIVE")}
    archive=defaultdict(Census);overlap=0
    for s in exclude_overlaps(sources):
        bars=s["bars"];overlap+=s["excluded_overlap"]
        for j in range(24,len(bars)):
            h,t=bars[j-24:j],bars[j]
            if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):continue
            f=features(h,t["from"]);label=proxy_label(t,"call")
            scopes["ALL"].add(f,label)
            if s["asset"] in ASSETS:scopes["EXISTING_FIVE"].add(f,label);archive[s["archive"]].add(f,label)
    return dict(status="DEVELOPMENT_M1_PROXY_ONLY",**FLAGS,rule=RULE,sources=len(sources),excluded_overlap_rows=overlap,
                scopes={k:v.report() for k,v in scopes.items()},existing_five_by_archive={k:v.report() for k,v in archive.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cache",type=Path)
    p.add_argument("--inventory",type=Path);p.add_argument("--archives",type=Path,nargs="+")
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if a.cache and not a.inventory and not a.archives:r=cached(a.cache)
    elif not a.cache and a.inventory and a.archives:
        if len(a.archives)!=len(ARCHIVES) or {x.name for x in a.archives}!=set(ARCHIVES):raise ValueError("INCOMPLETE_ARCHIVE_SET")
        inv=json.loads(a.inventory.read_bytes());known={s["manifest_sha256"] for s in inv["sources"] if s["kind"]=="HISTORICAL_M1"}
        r=historical([s for path in a.archives for s in load(path,known)])
    else:p.error("Choose cache or inventory and archives")
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    groups={"TOTAL":r["total"],**r["sessions"]} if "total" in r else r["scopes"]
    for k,v in groups.items():
        print(k,v["windows"],{n:(x["active"],x["aligned"],x["aligned_fraction"]) for n,x in v["axes"].items()},flush=True)

if __name__=="__main__":main()
