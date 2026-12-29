"""Development-only ablation: does the frozen sweep add information beyond recovery?

No outcome-dependent selection. Each frozen strict MIXTO candidate is paired
with the most recent unused prior no-sweep control in its own source, asset,
direction and pre-pattern drift sign. No claim of causal identification.
"""
import argparse
from collections import Counter,defaultdict
from bisect import bisect_left
import json
from pathlib import Path
from preparar_ventanas_desarrollo_v1 import FLAGS,KNOWN,verify_pair
from auditar_aceptacion_estructura_v1 import orient
from auditar_rechazo_tercios_v1 import strict_unique
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates,levels,closing_strength,room_near
from estrategias_contexto_fresco import _validar
from contrastar_rechazo_tercios_m1_v1 import ARCHIVES,load,exclude_overlaps
from cribar_compresion_m1 import ASSETS,proxy_label

RULE=dict(reference="UNCHANGED_GEO_FALSA_RUPTURA_2_MIXTO",
          control="SAME_RECOVERY_AND_ROOM_WITH_NEITHER_SIDE_SWEPT",
          matching=["source","asset","direction","prepattern_drift_sign"],
          control_time="LATEST_UNUSED_STRICTLY_EARLIER_WITHIN_SOURCE",
          reference_collision="VETO_BEFORE_RECEIPT_AND_REGIME",
          control_collision="ALLOW_OTHER_ASSETS_DESCRIPTIVE_ONLY",
          pairing="CHRONOLOGICAL_NO_REPLACEMENT_NO_LABELS",
          budget_ms=100,independent=False)

def classify(h):
    if len(h)!=24 or not _validar(h,24)[0]:return None,None,None,None
    state=diagnosticar_contexto(h)["estado"]
    if state not in ("RANGO","MIXTO"):return state,None,None,None
    prior,pen,confirm=h[2:-2],h[-2],h[-1]
    lo,hi,scale=levels(prior)
    drift=(prior[-1]["close"]>prior[0]["close"])-(prior[-1]["close"]<prior[0]["close"])
    ref=candidates(h,state)["GEO_FALSA_RUPTURA_2"]
    control=None
    if state=="MIXTO" and pen["low"]>=lo and pen["high"]<=hi:
        for d in ("call","put"):
            extends=confirm["close"]>pen["close"] if d=="call" else confirm["close"]<pen["close"]
            if extends and closing_strength(confirm,d) and room_near(confirm,d,lo,hi,scale):
                if control is not None:raise ValueError("AMBIGUOUS_CONTROL")
                control=d
    if ref and control:raise ValueError("OVERLAPPING_CLASSES")
    return state,ref,control,drift

def identity(r):return r["source"],r["asset"],r["minute"]

def stratum(r):return r["source"],r["asset"],r["direction"],r["drift"]

def pair_rows(ref,control):
    if len({identity(r) for r in ref+control})!=len(ref)+len(control):raise ValueError("DUPLICATE_WINDOW")
    pools=defaultdict(list)
    for r in control:
        if r["strict"] and r["regime"]=="MIXTO":pools[stratum(r)].append(r)
    times={}
    for k,p in pools.items():
        p.sort(key=lambda r:r["minute"]);times[k]=[r["minute"] for r in p]
    pairs=[];missing=[]
    for r in sorted(ref,key=lambda r:(r["minute"],r["source"],r["asset"])):
        k=stratum(r);i=bisect_left(times.get(k,[]),r["minute"])-1
        if i<0:missing.append(r);continue
        q=pools[k].pop(i);times[k].pop(i);pairs.append((r,q))
    return pairs,missing

def summarize(ref,control,outcomes):
    pairs,missing=pair_rows(ref,control)
    def win(r):return orient(outcomes[identity(r)],r["direction"])=="DIRECTIONAL_MATCH"
    def tally(rows):
        n=len(rows);w=sum(map(win,rows))
        return dict(n=n,matches=w,rate=w/n if n else None)
    cross=Counter((win(r),win(q)) for r,q in pairs)
    n=len(pairs)
    gaps=sorted((r["minute"]-q["minute"])//60 for r,q in pairs)
    return dict(reference=tally(ref),control_pool=tally(control),unmatched_reference=tally(missing),
                matched_reference=tally([r for r,q in pairs]),matched_control=tally([q for r,q in pairs]),
                both_match=cross[True,True],reference_only=cross[True,False],
                control_only=cross[False,True],neither_match=cross[False,False],
                paired_difference=(cross[True,False]-cross[False,True])/n if n else None,
                median_gap_minutes=(gaps[(n-1)//2]+gaps[n//2])/2 if n else None,
                max_gap_minutes=max(gaps) if n else None)

def add(h,key,ref,controls):
    state,d,c,drift=classify(h)
    if d:ref.append(dict(key,direction=d,regime=state,drift=drift))
    if c:controls.append(dict(key,direction=c,regime=state,drift=drift))

def cached(cache):
    seen=set();results={};all_ref=[];all_ctrl=[];all_out={}
    for path in sorted(cache.glob("*.features.json")):
        f,o=verify_pair(path.read_bytes(),path.with_name(path.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(f["manifest_sha256"]);ref=[];ctrl=[];out={}
        for r in f["windows"]:
            k=dict(source=f["session"],asset=r["asset"],minute=r["minute"],strict=r["strict"])
            add(r["history"],k,ref,ctrl)
            out[identity(k)]=o[(r["asset"],r["minute"],r["sequence"])]["call_label"]
        ref=strict_unique(ref,["MIXTO"]);ctrl=[r for r in ctrl if r["strict"]]
        results[f["session"]]=summarize(ref,ctrl,out)
        all_ref.extend(ref);all_ctrl.extend(ctrl);all_out.update(out)
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    return dict(status="DEVELOPMENT_ONLY",**FLAGS,rule=RULE,sessions=results,total=summarize(all_ref,all_ctrl,all_out))

def historical(sources):
    ref=[];ctrl=[];out={};windows=Counter();overlap=0
    for s in exclude_overlaps(sources):
        bars=s["bars"];overlap+=s["excluded_overlap"]
        for j in range(24,len(bars)):
            h,t=bars[j-24:j],bars[j]
            if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):continue
            windows["ALL"]+=1
            if s["asset"] in ASSETS:windows["EXISTING_FIVE"]+=1
            k=dict(source=s["sha256"],asset=s["asset"],minute=t["from"],strict=True)
            add(h,k,ref,ctrl)
            out[identity(k)]=proxy_label(t,"call")
    results={}
    for scope in ("ALL","EXISTING_FIVE"):
        keep=lambda r:scope=="ALL" or r["asset"] in ASSETS
        a=strict_unique([r for r in ref if keep(r)],["MIXTO"])
        b=[r for r in ctrl if keep(r)]
        results[scope]=dict(windows=windows[scope],**summarize(a,b,out))
    return dict(status="DEVELOPMENT_M1_PROXY_ONLY",**FLAGS,rule=RULE,sources=len(sources),
                excluded_overlap_rows=overlap,results=results)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cache",type=Path)
    p.add_argument("--inventory",type=Path);p.add_argument("--archives",type=Path,nargs="+")
    p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    if a.cache and not a.inventory and not a.archives:r=cached(a.cache)
    elif not a.cache and a.inventory and a.archives:
        if len(a.archives)!=len(ARCHIVES) or {x.name for x in a.archives}!=set(ARCHIVES):raise ValueError("INCOMPLETE_ARCHIVE_SET")
        inv=json.loads(a.inventory.read_bytes());known={s["manifest_sha256"] for s in inv["sources"] if s["kind"]=="HISTORICAL_M1"}
        r=historical([s for path in a.archives for s in load(path,known)])
    else:p.error("Choose cache or inventory and archives")
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":main()
