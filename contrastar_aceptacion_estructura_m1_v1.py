"""Same fixed acceptance/rejection classification on consumed historical OHLC."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
from auditar_aceptacion_estructura_v1 import detect,ACCEPT,REJECT,REGIMES,RULE
from auditar_rechazo_tercios_v1 import strict_unique,label_summary
from preparar_ventanas_desarrollo_v1 import FLAGS
from contrastar_rechazo_tercios_m1_v1 import ARCHIVES,load,exclude_overlaps
from cribar_compresion_m1 import ASSETS,proxy_label
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates


def screen(s):
    new=[];old=[];denom=0;bars=s["bars"]
    for j in range(24,len(bars)):
        h,t=bars[j-24:j],bars[j]
        if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):continue
        denom+=1
        sig=detect(h);key=dict(asset=s["asset"],archive=s["archive"],minute=t["from"],strict=True)
        if sig:
            n,d,state=sig;new.append(dict(**key,detector=n,direction=d,regime=state,label=proxy_label(t,d)))
        state=diagnosticar_contexto(h)["estado"];d=candidates(h,state)["GEO_FALSA_RUPTURA_2"]
        if d:old.append(dict(**key,direction=d,regime=state,label=proxy_label(t,d)))
    return new,old,denom


def audit(sources):
    new=[];old=[];coverage=Counter();by_archive=defaultdict(Counter);overlap=0
    for s in exclude_overlaps(sources):
        n,o,count=screen(s);new.extend(n);old.extend(o);overlap+=s["excluded_overlap"]
        coverage["ALL"]+=count;by_archive["ALL"][s["archive"]]+=count
        if s["asset"] in ASSETS:coverage["EXISTING_FIVE"]+=count;by_archive["EXISTING_FIVE"][s["archive"]]+=count
    result={}
    for scope in ("ALL","EXISTING_FIVE"):
        pred=lambda r:scope=="ALL" or r["asset"] in ASSETS
        a=strict_unique([r for r in new if pred(r)],REGIMES)
        b=strict_unique([r for r in old if pred(r)],["MIXTO"])
        denom=coverage[scope]
        result[scope]=dict(windows=denom,union=label_summary(a,denom),reference=label_summary(b,denom),
            classes={name:label_summary([r for r in a if r["detector"]==name],denom) for name in (ACCEPT,REJECT)},
            by_archive={k:dict(union=label_summary([r for r in a if r["archive"]==k],by_archive[scope][k]),
                classes={name:label_summary([r for r in a if r["archive"]==k and r["detector"]==name],by_archive[scope][k]) for name in (ACCEPT,REJECT)})
                for k in sorted(ARCHIVES)})
    return dict(status="DEVELOPMENT_M1_PROXY_ONLY",**FLAGS,rule=RULE,sources=len(sources),excluded_overlap_rows=overlap,results=result)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("inventory",type=Path);p.add_argument("archives",type=Path,nargs="+");p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if len(a.archives)!=len(ARCHIVES) or {x.name for x in a.archives}!=set(ARCHIVES):raise ValueError("INCOMPLETE_ARCHIVE_SET")
    inv=json.loads(a.inventory.read_bytes());known={s["manifest_sha256"] for s in inv["sources"] if s["kind"]=="HISTORICAL_M1"}
    sources=[s for path in a.archives for s in load(path,known)]
    result=audit(sources)
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    for k,v in result["results"].items():
        print(k,v["windows"],{n:{x:d[x] for x in ("candidates","DIRECTIONAL_MATCH","rate","coverage","hypothetical_pnl_075","complete_blocks","blocks_at_least_12")} for n,d in [("union",v["union"]),("reference",v["reference"]),*v["classes"].items()]})

if __name__=="__main__":main()
