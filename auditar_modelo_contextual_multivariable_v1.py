"""Offline, consumed development only. Compare a fixed nonlinear model with
and without causal technical indicators. No official memory, orders, tuning
or promotion. Fixed chronological boundaries from previous experiment.
"""
import argparse,json,statistics,math
from collections import Counter
from pathlib import Path
from contrastar_rechazo_tercios_m1_v1 import ARCHIVES,load,exclude_overlaps
from cribar_compresion_m1 import ASSETS,proxy_label,validate_bar
from preparar_ventanas_desarrollo_v1 import FLAGS,KNOWN,verify_pair
from auditar_aceptacion_estructura_v1 import orient
from auditar_rechazo_tercios_v1 import label_summary

CUT1=1789494660;CUT2=1789627560;PURGE=24*60
NAMES=("return_1","return_3","return_6","return_12","return_23","body","range","lower_wick","upper_wick",
       "ema5_gap","ema13_gap","ema_cross","ema13_slope3","bollinger_z20","bollinger_width20",
       "range_position","efficiency","recent_vol_ratio","support_dist","resistance_dist",
       "support_touches","resistance_touches","support_age","resistance_age","sweep_support","sweep_resistance")
BASE=9
PARAMS=dict(max_iter=100,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=10.0,
            learning_rate=.05,early_stopping=False,random_state=42)
RULE=dict(history=24,cut1=CUT1,cut2=CUT2,purge_seconds=PURGE,train_scope="ALL_77_CONSUMED_SOURCES_BEFORE_CUT1",
          primary_scope=list(ASSETS),features=list(NAMES),baseline_features=list(NAMES[:BASE]),
          model="HistGradientBoostingClassifier_multiclass",params=PARAMS,threshold=.60,
          collision="VETO_ALL_ELIGIBLE_PER_MINUTE",flat_in_denominator=True,
          no_asset_id=True,no_refit=True,independent=False)
LABELS=("DIRECTIONAL_MISMATCH","FLAT","DIRECTIONAL_MATCH")

def ema(c,period):
    a=2/(period+1);out=[c[0]]
    for x in c[1:]:out.append(a*x+(1-a)*out[-1])
    return out

def feature_vector(h,minute):
    if len(h)!=24:raise ValueError("NEED_24_CLOSED")
    for i,b in enumerate(h):
        validate_bar(b)
        if b["from"]!=minute-(24-i)*60:raise ValueError("NONCAUSAL_WINDOW")
    c=[b["close"] for b in h];p=h[:-1];last=h[-1];z=c[-1]
    scale=statistics.median(b["high"]-b["low"] for b in p)
    if scale<=0:return None
    o=last["open"];lo=last["low"];hi=last["high"]
    base=[(z-c[-1-k])/scale for k in (1,3,6,12,23)]+[(z-o)/scale,(hi-lo)/scale,(min(o,z)-lo)/scale,(hi-max(o,z))/scale]
    e5,e13=ema(c,5),ema(c,13);mean=statistics.mean(c[-20:]);sd=statistics.pstdev(c[-20:])
    low=min(b["low"] for b in p);high=max(b["high"] for b in p)
    distance=sum(abs(b-a) for a,b in zip(c,c[1:]));width=high-low
    # Pivots confirmed strictly before last closed bar; fallback to prior extremes.
    lows=[(b["low"],i) for i,(a,b,d) in enumerate(zip(p,p[1:],p[2:]),1) if b["low"]<min(a["low"],d["low"]) and b["low"]<=c[-2]]
    highs=[(b["high"],i) for i,(a,b,d) in enumerate(zip(p,p[1:],p[2:]),1) if b["high"]>max(a["high"],d["high"]) and b["high"]>=c[-2]]
    support,si=max(lows,default=(low,max(i for i,b in enumerate(p) if b["low"]==low)))
    resistance,ri=min(highs,default=(high,max(i for i,b in enumerate(p) if b["high"]==high)))
    extra=[(z-e5[-1])/scale,(z-e13[-1])/scale,(e5[-1]-e13[-1])/scale,(e13[-1]-e13[-4])/scale,
           (z-mean)/sd if sd else 0,4*sd/scale,(z-low)/width if width else .5,
           (z-c[0])/distance if distance else 0,
           statistics.median(b["high"]-b["low"] for b in h[-4:])/scale,
           (z-support)/scale,(resistance-z)/scale,
           sum(abs(b["low"]-support)<=.25*scale for b in p),
           sum(abs(b["high"]-resistance)<=.25*scale for b in p),
           (23-si)/23,(23-ri)/23,
           float(lo<support<z),float(z<resistance<hi)]
    v=base+extra
    if len(v)!=len(NAMES) or not all(math.isfinite(x) for x in v):raise ValueError("INVALID_FEATURES")
    return tuple(max(-20.,min(20.,x)) for x in v)

def partition(t):
    if t<CUT1:return "TRAIN"
    if CUT1+PURGE<=t<CUT2:return "LATER_1"
    if t>=CUT2+PURGE:return "LATER_2"
    return "PURGED"

def m1(sources):
    rows=[];overlap=0;count=Counter();seen=set()
    for s in exclude_overlaps(sources):
        overlap+=s["excluded_overlap"];bars=s["bars"];asset=s["asset"]
        for i in range(24,len(bars)):
            h,t=bars[i-24:i],bars[i];minute=t["from"]
            if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):continue
            ident=(asset,minute)
            if ident in seen:raise ValueError("DUPLICATE_WINDOW")
            seen.add(ident);part=partition(minute);count[part]+=1
            if asset in ASSETS:count["five_"+part]+=1
            if part=="PURGED":continue
            if part!="TRAIN" and asset not in ASSETS:continue
            v=feature_vector(h,minute)
            if v is None:count["no_scale_"+part]+=1;continue
            rows.append(dict(asset=asset,minute=minute,part=part,x=v,label=proxy_label(t,"call")))
    return rows,overlap,dict(count)

def prediction(p):
    down,flat,up=p
    if up==down or flat>=max(up,down):return None
    return ("call",float(up)) if up>down else ("put",float(down))

def evaluate(rows,probs,denom):
    if len(rows)!=len(probs):raise ValueError("PREDICTION_LENGTH_MISMATCH")
    assigned=[];eligible=[]
    for r,p in zip(rows,probs):
        pred=prediction(p)
        if pred is None:continue
        d,score=pred;item=(r,d,score);assigned.append(item)
        if score>=RULE["threshold"]:eligible.append(item)
    collisions=Counter(r["minute"] for r,d,s in eligible)
    selected=[x for x in eligible if collisions[x[0]["minute"]]==1]
    def summarize(xs,blocks=False):
        v=label_summary([dict(label=orient(r["label"],d)) for r,d,s in sorted(xs,key=lambda x:(x[0]["minute"],x[0]["asset"]))],denom)
        if not blocks:
            for k in ("blocks","complete_blocks","blocks_at_least_12"):v.pop(k)
        return v
    return dict(windows=denom,feature_rows=len(rows),assigned=summarize(assigned),
                eligible=summarize(eligible),unique=summarize(selected,True),
                score_bins={f"{a}-{b}":summarize([x for x in assigned if a<=x[2]<b]) for a,b in ((0,.5),(.5,.55),(.55,.6),(.6,.65),(.65,.7),(.7,1.01))})

def transfer(cache,train_end):
    out={};seen=set()
    for fpath in sorted(cache.glob("*.features.json")):
        f,o=verify_pair(fpath.read_bytes(),fpath.with_name(fpath.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(f["manifest_sha256"]);rows=[]
        for r in f["windows"]:
            if r["asset"] not in ASSETS or r["minute"]-PURGE<train_end+60:raise ValueError("TRANSFER_OVERLAP")
            if not r["strict"]:continue
            v=feature_vector(r["history"],r["minute"])
            if v is not None:rows.append(dict(asset=r["asset"],minute=r["minute"],x=v,label=o[(r["asset"],r["minute"],r["sequence"])]["call_label"]))
        out[f["session"]]=(rows,f["coverage"]["windows"])
    if seen!=set(KNOWN):raise ValueError("INCOMPLETE_CACHE")
    return out

def main():
    import numpy as np
    import sklearn
    from sklearn.ensemble import HistGradientBoostingClassifier
    from threadpoolctl import threadpool_limits
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("inventory",type=Path);p.add_argument("archives",type=Path,nargs="+")
    p.add_argument("--cache",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if len(a.archives)!=len(ARCHIVES) or {p.name for p in a.archives}!=set(ARCHIVES):raise ValueError("INCOMPLETE_ARCHIVES")
    inv=json.loads(a.inventory.read_bytes());known={s["manifest_sha256"] for s in inv["sources"] if s["kind"]=="HISTORICAL_M1"}
    sources=[s for p in a.archives for s in load(p,known)];rows,overlap,census=m1(sources)
    train=[r for r in rows if r["part"]=="TRAIN"];last=max(r["minute"] for r in train)
    groups={part:[r for r in rows if r["part"]==part and r["asset"] in ASSETS] for part in ("TRAIN","LATER_1","LATER_2")}
    if any(not g for g in groups.values()):raise ValueError("EMPTY_GROUP")
    if any(r["minute"]-PURGE<last+60 for g in ("LATER_1","LATER_2") for r in groups[g]):raise ValueError("TRAIN_FEATURE_OVERLAP")
    datasets={k:(v,census["five_"+k]) for k,v in groups.items()}|transfer(a.cache,last)
    x=np.array([r["x"] for r in train]);y=np.array([LABELS.index(r["label"]) for r in train])
    results={}
    with threadpool_limits(limits=4):
        for name,n in (("price_only",BASE),("full_context",len(NAMES))):
            model=HistGradientBoostingClassifier(**PARAMS).fit(x[:,:n],y)
            if list(model.classes_)!=[0,1,2]:raise ValueError("MISSING_CLASS")
            results[name]={}
            for k,(v,denom) in datasets.items():
                prob=model.predict_proba(np.array([r["x"] for r in v])[:,:n])
                result=evaluate(v,prob,denom);results[name][k]=result
                print(name,k,denom,{n:(result[n]["DIRECTIONAL_MATCH"],result[n]["candidates"]) for n in ("assigned","eligible","unique")},flush=True)
    report=dict(status="DEVELOPMENT_ONLY",**FLAGS,rule=RULE,sources=len(sources),excluded_overlap_rows=overlap,
                train_rows=len(train),train_end=last,train_labels=dict(Counter(r["label"] for r in train)),census=census,
                software=dict(numpy=np.__version__,sklearn=sklearn.__version__),results=results)
    with a.output.open("x") as out:json.dump(report,out,indent=2,allow_nan=False)
if __name__=="__main__":main()
