"""Fixed development-only internal pivot interaction, not a trading rule.

Confirmed adjacent-bar extrema in 22 PRIOR closed bars, closest levels
bracketing the last prior close, then two closed interaction bars. No
target data, outcomes, parameter search or operational authority.
"""
import argparse,json
from collections import Counter
from math import isfinite
from pathlib import Path
from preparar_ventanas_desarrollo_v1 import FLAGS,KNOWN,verify_pair
from auditar_aceptacion_estructura_v1 import orient
from auditar_rechazo_tercios_v1 import strict_unique,label_summary
from contexto_mercado_fresco import diagnosticar_contexto
from contrastar_rechazo_tercios_m1_v1 import ARCHIVES,load,exclude_overlaps
from cribar_compresion_m1 import ASSETS,proxy_label

REJECTION="INTERNAL_PIVOT_REJECTION"
CONTINUATION="INTERNAL_PIVOT_CROSS_CONTINUATION"
REGIMES=("RANGO","MIXTO","TENDENCIA_ALCISTA","TENDENCIA_BAJISTA")
RULE=dict(prior_bars=22,pattern_bars=2,pivot="STRICT_ADJACENT_HIGH_OR_LOW_CONFIRMED_INSIDE_PRIOR",
          bracket="NEAREST_PIVOT_BELOW_AND_ABOVE_LAST_PRIOR_CLOSE",
          interaction="PENULTIMATE_TOUCH_ONE_SIDE_ONLY_CONFIRM_NO_OPPOSITE_TOUCH",
          rejection="FINAL_CLOSE_STRICTLY_INSIDE_BRACKET_AND_DIRECTIONAL_EXTENSION",
          continuation="BOTH_CLOSES_STRICTLY_BEYOND_SAME_LEVEL_AND_DIRECTIONAL_EXTENSION",
          body_direction_required=True,close_on_level_abstains=True,
          prior_regimes=list(REGIMES),strict_receipt=True,
          collision_policy="EXCLUDE_ALL_ACROSS_CLASSES_BEFORE_RECEIPT",budget_ms=100)

def bracket(prior):
    if len(prior)!=22:raise ValueError("INVALID_PRIOR_LENGTH")
    price=prior[-1]["close"];lows=[];highs=[]
    for a,b,c in zip(prior,prior[1:],prior[2:]):
        if b["low"]<min(a["low"],c["low"]) and b["low"]<price:lows.append(b["low"])
        if b["high"]>max(a["high"],c["high"]) and b["high"]>price:highs.append(b["high"])
    return (max(lows),min(highs)) if lows and highs else None

def detect(h):
    if len(h)!=24:return None
    if any(type(v["from"]) is not int or v["from"]%60 or v["end"]!=v["from"]+60 or
           any(type(v[k]) not in (int,float) or not isfinite(v[k]) or v[k]<=0 for k in ("open","high","low","close")) or
           not v["low"]<=min(v["open"],v["close"])<=max(v["open"],v["close"])<=v["high"] for v in h):return None
    if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:])):return None
    prior,pen,confirm=h[:22],h[-2],h[-1]
    state=diagnosticar_contexto(prior)["estado"]
    if state not in REGIMES:return None
    levels=bracket(prior)
    if levels is None:return None
    lo,hi=levels
    low=pen["low"]<=lo;high=pen["high"]>=hi
    if low==high or (low and confirm["high"]>=hi) or (high and confirm["low"]<=lo):return None
    if confirm["close"] in (lo,hi):return None
    if low:
        if lo<confirm["close"]<hi and confirm["close"]>max(confirm["open"],pen["close"]):return REJECTION,"call",state
        if pen["close"]<lo and confirm["close"]<min(lo,confirm["open"],pen["close"]):return CONTINUATION,"put",state
    else:
        if lo<confirm["close"]<hi and confirm["close"]<min(confirm["open"],pen["close"]):return REJECTION,"put",state
        if pen["close"]>hi and confirm["close"]>max(hi,confirm["open"],pen["close"]):return CONTINUATION,"call",state
    return None

def add(h,key,rows):
    x=detect(h)
    if x:
        name,d,state=x;rows.append(dict(key,detector=name,direction=d,regime=state))

def summarize(rows,outcomes,denom):
    selected=strict_unique(rows,REGIMES)
    labeled=[dict(r,label=orient(outcomes[(r["source"],r["asset"],r["minute"])],r["direction"])) for r in selected]
    return dict(windows=denom,raw_candidates=len(rows),union=label_summary(labeled,denom),
                classes={k:label_summary([r for r in labeled if r["detector"]==k],denom) for k in (REJECTION,CONTINUATION)})

def cached(cache):
    seen=set();results={}
    for p in sorted(cache.glob("*.features.json")):
        f,o=verify_pair(p.read_bytes(),p.with_name(p.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(f["manifest_sha256"]);rows=[];out={}
        for r in f["windows"]:
            k=dict(source=f["session"],asset=r["asset"],minute=r["minute"],strict=r["strict"])
            add(r["history"],k,rows);out[(k["source"],k["asset"],k["minute"])]=o[(r["asset"],r["minute"],r["sequence"])]["call_label"]
        results[f["session"]]=summarize(rows,out,f["coverage"]["windows"])
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    return dict(status="DEVELOPMENT_ONLY",**FLAGS,rule=RULE,sessions=results)

def historical(sources):
    rows=[];out={};windows=Counter();overlap=0
    for s in exclude_overlaps(sources):
        bars=s["bars"];overlap+=s["excluded_overlap"]
        for j in range(24,len(bars)):
            h,t=bars[j-24:j],bars[j]
            if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):continue
            windows["ALL"]+=1
            if s["asset"] in ASSETS:windows["EXISTING_FIVE"]+=1
            k=dict(source=s["sha256"],asset=s["asset"],minute=t["from"],strict=True)
            add(h,k,rows)
            out[(k["source"],k["asset"],k["minute"])]=proxy_label(t,"call")
    return dict(status="DEVELOPMENT_M1_PROXY_ONLY",**FLAGS,rule=RULE,sources=len(sources),excluded_overlap_rows=overlap,
                scopes={scope:summarize([r for r in rows if scope=="ALL" or r["asset"] in ASSETS],out,windows[scope]) for scope in ("ALL","EXISTING_FIVE")})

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
    for k,v in r.get("sessions",r.get("scopes",{})).items():
        print(k,v["windows"],v["raw_candidates"],{n:{x:d[x] for x in ("candidates","DIRECTIONAL_MATCH","rate","coverage","hypothetical_pnl_075","complete_blocks","blocks_at_least_12")} for n,d in [("union",v["union"]),*v["classes"].items()]},flush=True)
if __name__=="__main__":main()
