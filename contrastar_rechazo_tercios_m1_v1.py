"""Exactly the frozen outer-thirds development rule, historical OHLC proxy.

All four consumed archives; exclude overlapping asset intervals from BOTH
sources. No retuning after replay, no orders, no confirmatory evidence.
"""
import argparse
from collections import Counter,defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile
from auditar_rechazo_tercios_v1 import detect,strict_unique,label_summary,RULE
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates
from cribar_compresion_m1 import ASSETS,validate_bar,proxy_label

ARCHIVES={
 "data_backtest_1m_actual_20260918_raw.zip":"dd6ac5ebfdad68a1bd7363694c615a359ecc42bb9d55dc02aa22840c40daedec",
 "data_backtest_oos.zip":"486ce8a9b39cd80ae22869228399f69a065fad9549b41606566026125139df60",
 "data_backtest_oos3_d6_raw.zip":"70731ea5615edaeb9f6225a00944ef9227d702992572361bf6433d35e62a9892",
 "data_backtest_oos_d55 (2).zip":"2b5c383d733fb74503c2da1f598114d624511de9bacda3fad542dfc4914601a8",
}
MAX_ARCHIVE=64*1024*1024
MAX_MEMBER=8*1024*1024


def load(path,known):
    path=Path(path)
    if path.name not in ARCHIVES or path.stat().st_size>MAX_ARCHIVE:raise ValueError("UNKNOWN_DEVELOPMENT_ARCHIVE")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ARCHIVES[path.name]:raise ValueError("ARCHIVE_HASH_MISMATCH")
    output=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members=z.infolist()
        if len({i.filename for i in members})!=len(members) or sum(i.file_size for i in members)>MAX_ARCHIVE:
            raise ValueError("INVALID_ARCHIVE_LAYOUT")
        for m in members:
            if m.is_dir():continue
            if not m.filename.endswith(".csv") or m.file_size>MAX_MEMBER:raise ValueError("UNEXPECTED_MEMBER")
            data=z.read(m);h=hashlib.sha256(data).hexdigest()
            if h not in known:raise ValueError("UNCONSUMED_MEMBER")
            r=csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
            fields={"activo","from","open","max","min","close"}
            if not r.fieldnames or not fields<=set(r.fieldnames) or len(set(r.fieldnames))!=len(r.fieldnames):raise ValueError("INVALID_CSV_HEADER")
            bars=[];asset=None
            for row in r:
                if None in row or any(v is None for v in row.values()):raise ValueError("MALFORMED_CSV")
                if asset is None:asset=row["activo"]
                if not asset or row["activo"]!=asset:raise ValueError("MIXED_ASSET")
                t=int(row["from"]);b=dict({"from":t},end=t+60,open=float(row["open"]),high=float(row["max"]),low=float(row["min"]),close=float(row["close"]))
                validate_bar(b)
                if bars and bars[-1]["from"]>=t:raise ValueError("INVALID_BAR_ORDER")
                bars.append(b)
            if not bars:raise ValueError("EMPTY_SOURCE")
            output.append(dict(archive=path.name,asset=asset,sha256=h,bars=bars))
    return output


def exclude_overlaps(sources):
    groups=defaultdict(list)
    for s in sources:groups[s["asset"]].append(s)
    for s in sources:
        bars=s["bars"];a,b=bars[0]["from"],bars[-1]["from"]
        overlaps=[]
        for other in groups[s["asset"]]:
            if other is s:continue
            lo=max(a,other["bars"][0]["from"]);hi=min(b,other["bars"][-1]["from"])
            if lo<=hi:overlaps.append((lo,hi))
        keep=[x for x in bars if not any(lo<=x["from"]<=hi for lo,hi in overlaps)]
        yield dict(s,bars=keep,excluded_overlap=len(bars)-len(keep))


def screen(s):
    new=[];old=[];coverage=Counter()
    bars=s["bars"]
    for j in range(24,len(bars)):
        h,t=bars[j-24:j],bars[j]
        if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):continue
        coverage["all_contiguous_windows"]+=1
        state=diagnosticar_contexto(h)["estado"]
        if state not in RULE["regimes"]:continue
        coverage[state]+=1
        n=detect(h,state);o=candidates(h,state)["GEO_FALSA_RUPTURA_2"]
        for d,dest in ((n,new),(o,old)):
            if d:dest.append(dict(asset=s["asset"],archive=s["archive"],minute=t["from"],direction=d,
                                  regime=state,strict=True,label=proxy_label(t,d)))
    return new,old,coverage


def audit(sources):
    new=[];old=[];coverage=defaultdict(Counter);by_archive=defaultdict(lambda:defaultdict(Counter));overlap=0
    for s in exclude_overlaps(sources):
        n,o,c=screen(s);overlap+=s["excluded_overlap"];new.extend(n);old.extend(o)
        for scope in ("ALL","EXISTING_FIVE"):
            if scope=="ALL" or s["asset"] in ASSETS:
                coverage[scope].update(c);by_archive[scope][s["archive"]].update(c)
    result={}
    for scope in ("ALL","EXISTING_FIVE"):
        pred=lambda r:scope=="ALL" or r["asset"] in ASSETS
        a=strict_unique([r for r in new if pred(r)],RULE["regimes"])
        b=strict_unique([r for r in old if pred(r)],["MIXTO"])
        denom=coverage[scope]["all_contiguous_windows"]
        result[scope]=dict(coverage=dict(coverage[scope]),hypothesis=label_summary(a,denom),
                           reference=label_summary(b,denom),by_archive={
            k:dict(hypothesis=label_summary([r for r in a if r["archive"]==k],by_archive[scope][k]["all_contiguous_windows"]),
                   reference=label_summary([r for r in b if r["archive"]==k],by_archive[scope][k]["all_contiguous_windows"]))
            for k in sorted(ARCHIVES)})
    return dict(status="DEVELOPMENT_M1_PROXY_ONLY",evaluation_sealed=True,confirmatory_evidence=False,
                authorizes_learning=False,authorizes_trades=False,sources=len(sources),
                excluded_overlap_rows=overlap,results=result)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("inventory",type=Path)
    p.add_argument("archives",type=Path,nargs="+");p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if len(a.archives)!=len(ARCHIVES) or {x.name for x in a.archives}!=set(ARCHIVES):raise ValueError("INCOMPLETE_ARCHIVE_SET")
    inv=json.loads(a.inventory.read_bytes());known={s["manifest_sha256"] for s in inv["sources"] if s["kind"]=="HISTORICAL_M1"}
    sources=[s for p in a.archives for s in load(p,known)]
    result=audit(sources)
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    for k,v in result["results"].items():
        print(k,v["coverage"],{n:{x:v[n][x] for x in ("candidates","DIRECTIONAL_MATCH","rate","coverage","hypothetical_pnl_075","complete_blocks","blocks_at_least_12")} for n in ("hypothesis","reference")})

if __name__=="__main__":main()
