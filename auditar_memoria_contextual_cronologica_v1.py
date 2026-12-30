"""Offline contextual frequency memory, not the official memory or broker.

One fixed pattern, historical five assets, globally chronological 60/20/20
development split by distinct target minute, purge 24 minutes at boundaries.
Train only on earlier data; no adjustment or update on later splits. Exact
context similarity, Laplace directional score including flats, minimum support
50 and 60% score. Already-consumed data, never confirmatory evidence.
"""
import argparse,json
from collections import Counter,defaultdict
from pathlib import Path
from auditar_caracteristicas_preentrada_v1 import features
from contrastar_rechazo_tercios_m1_v1 import ARCHIVES,load,exclude_overlaps
from cribar_compresion_m1 import ASSETS,proxy_label
from preparar_ventanas_desarrollo_v1 import FLAGS,KNOWN,verify_pair
from auditar_aceptacion_estructura_v1 import orient
from auditar_rechazo_tercios_v1 import label_summary

RULE=dict(scope=list(ASSETS),key=["regime","prior_drift","recent_drift","range_location","wick_imbalance"],
          split="GLOBAL_DISTINCT_MINUTES_60_20_20",purge_seconds=24*60,
          min_support=50,score_threshold=.60,score="(directional_matches+1)/(all_train_windows+2)",
          flat_in_denominator=True,train_only=True,collision="ALL_ELIGIBLE_SAME_MINUTE_VETO",
          target="M1_OPEN_CLOSE; TRANSFER_INTRAVELA_PROXY_PLUS100MS",independent=False)
LABELS=("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")

def key(history,minute):
    f=features(history,minute);s=f["scores"]
    return (f["regime"],s["prior_drift"],s["recent_drift"],s["range_location"],s["wick_imbalance"])

def split(rows):
    times=sorted({r["minute"] for r in rows})
    if len(times)<100:raise ValueError("INSUFFICIENT_MINUTES")
    a,b=times[len(times)*3//5],times[len(times)*4//5]
    purge=RULE["purge_seconds"]
    groups={"TRAIN":[],"LATER_1":[],"LATER_2":[]}
    removed=0
    for r in rows:
        t=r["minute"]
        if t<a:groups["TRAIN"].append(r)
        elif a+purge<=t<b:groups["LATER_1"].append(r)
        elif t>=b+purge:groups["LATER_2"].append(r)
        else:removed+=1
    if any(not v for v in groups.values()):raise ValueError("EMPTY_SPLIT")
    for left,right in (("TRAIN","LATER_1"),("LATER_1","LATER_2")):
        if max(r["minute"] for r in groups[left])+60>min(r["minute"] for r in groups[right])-purge:raise ValueError("SPLIT_OVERLAP")
    return groups,dict(first_later_minute=a,second_later_minute=b,purged=removed)

def fit(train):
    cells=defaultdict(Counter)
    for r in train:
        if r["label"] not in LABELS:raise ValueError("INVALID_LABEL")
        cells[r["key"]][r["label"]]+=1
    return dict(cells)

def predict(cells,k):
    c=cells.get(k,{});n=sum(c.values())
    if n<RULE["min_support"]:return None
    call=c.get(LABELS[0],0);put=c.get(LABELS[1],0)
    if call==put:return None
    return ("call" if call>put else "put"),(max(call,put)+1)/(n+2)

def evaluate(rows,cells,denom=None):
    # Separate label join from direction/eligibility; no fitting on these rows.
    supported=[];eligible=[]
    for r in rows:
        pred=predict(cells,r["key"])
        if pred is None:continue
        d,score=pred
        item=(r,d,score)
        supported.append(item)
        if score>=RULE["score_threshold"]:eligible.append(item)
    collisions=Counter(r["minute"] for r,d,s in eligible)
    selected=sorted([x for x in eligible if collisions[x[0]["minute"]]==1],key=lambda x:x[0]["minute"])
    def summary(items):
        return label_summary([dict(label=orient(r["label"],d)) for r,d,s in sorted(items,key=lambda x:(x[0]["minute"],x[0]["asset"]))],len(rows) if denom is None else denom)
    bins={}
    for lo,hi in ((.5,.55),(.55,.6),(.6,.65),(.65,.7),(.7,1.01)):
        bins[f"{lo}-{hi}"]=summary([x for x in supported if lo<=x[2]<hi])
    return dict(windows=len(rows) if denom is None else denom,feature_rows=len(rows),supported=summary(supported),
                score_eligible=summary(eligible),unique=summary(selected),bins=bins)

def rows_m1(sources):
    rows=[];overlap=0
    for s in exclude_overlaps(sources):
        if s["asset"] not in ASSETS:continue
        overlap+=s["excluded_overlap"];bars=s["bars"]
        for i in range(24,len(bars)):
            h,t=bars[i-24:i],bars[i]
            if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):continue
            rows.append(dict(asset=s["asset"],minute=t["from"],key=key(h,t["from"]),label=proxy_label(t,"call")))
    if len({(r["asset"],r["minute"]) for r in rows})!=len(rows):raise ValueError("DUPLICATE_WINDOW")
    return rows,overlap

def transfer(cache,cells,train_end):
    results={};seen=set()
    for p in sorted(cache.glob("*.features.json")):
        f,o=verify_pair(p.read_bytes(),p.with_name(p.name.replace(".features.",".outcomes.")).read_bytes())
        sha=f["manifest_sha256"]
        if sha in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(sha);rows=[]
        for r in f["windows"]:
            if r["asset"] not in ASSETS:raise ValueError("UNEXPECTED_ASSET")
            if r["minute"]-24*60<train_end+60:raise ValueError("TRANSFER_FEATURE_OVERLAP")
            if not r["strict"]:continue
            rows.append(dict(asset=r["asset"],minute=r["minute"],key=key(r["history"],r["minute"]),
                            label=o[(r["asset"],r["minute"],r["sequence"])]["call_label"]))
        results[f["session"]]=evaluate(rows,cells,f["coverage"]["windows"])
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    return results

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path);p.add_argument("archives",type=Path,nargs="+")
    p.add_argument("--cache",required=True,type=Path);p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    if len(a.archives)!=len(ARCHIVES) or {x.name for x in a.archives}!=set(ARCHIVES):raise ValueError("INCOMPLETE_ARCHIVES")
    inv=json.loads(a.inventory.read_bytes());known={s["manifest_sha256"] for s in inv["sources"] if s["kind"]=="HISTORICAL_M1"}
    sources=[s for path in a.archives for s in load(path,known)]
    rows,overlap=rows_m1(sources);groups,bounds=split(rows);train=groups["TRAIN"];cells=fit(train)
    train_end=max(r["minute"] for r in train)
    results={k:dict(minute_min=min(r["minute"] for r in v),minute_max=max(r["minute"] for r in v),**evaluate(v,cells)) for k,v in groups.items()}
    tr=transfer(a.cache,cells,train_end)
    result=dict(status="DEVELOPMENT_ONLY",**FLAGS,rule=RULE,sources=len(sources),excluded_overlap_rows_five=overlap,
                pattern_cells=len(cells),supported_cells=sum(sum(c.values())>=RULE["min_support"] for c in cells.values()),
                eligible_cells=sum((p:=predict(cells,k)) is not None and p[1]>=RULE["score_threshold"] for k in cells),
                boundaries=bounds,m1=results,intravela=tr)
    with a.output.open("x") as out:json.dump(result,out,indent=2,allow_nan=False)
    for k,v in {**results,**tr}.items():
        print(k,v["windows"],{x:(v[x]["DIRECTIONAL_MATCH"],v[x]["candidates"]) for x in ("supported","score_eligible","unique")},flush=True)
if __name__=="__main__":main()
