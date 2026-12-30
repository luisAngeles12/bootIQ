"""Root-cause coverage/target comparison, development-only, no detector fit.

Compare 24 vs 181 preceding complete contiguous closed candles, and the
same M1 open/close direction versus existing +100ms intravela proxy label.
181 coverage is geometry only, NOT verified receipt context or bot replay.
"""
import argparse, hashlib, json
from collections import Counter,defaultdict
from pathlib import Path
from almacenar_intravela_v2 import open_segment
from auditar_minutos_intravela_v3 import reconstruir
from preparar_ventanas_desarrollo_v1 import FLAGS,KNOWN,verify_pair,digest
from contrastar_rechazo_tercios_m1_v1 import ARCHIVES,load,exclude_overlaps
from cribar_compresion_m1 import ASSETS,proxy_label

def windows(bars):
    run=0;previous=None
    for b in bars:
        if previous is not None and b["from"]<=previous:raise ValueError("NONINCREASING_BARS")
        run=run+1 if previous is not None and b["from"]==previous+60 else 1
        previous=b["from"]
        if run>=25:yield b,run>=182

def compare(bars,f,out):
    targets={};coverage=Counter()
    for asset,series in bars.items():
        for b,long in windows(series):
            coverage["contiguous_24"]+=1
            coverage["contiguous_181"]+=int(long)
            targets[asset,b["from"]]=(b,long)
    if coverage["contiguous_24"]!=f["coverage"]["windows"]:raise ValueError("CACHE_DENOMINATOR_MISMATCH")
    matrix=Counter();strict_matrix=Counter();long_matrix=Counter()
    for r in f["windows"]:
        b,long=targets[(r["asset"],r["minute"])]
        a=proxy_label(b,"call");p=out[(r["asset"],r["minute"],r["sequence"])]["call_label"]
        matrix[a,p]+=1
        if r["strict"]:
            strict_matrix[a,p]+=1
            if long:long_matrix[a,p]+=1
        coverage["cache_181"]+=int(long)
        coverage["strict_24"]+=int(r["strict"])
        coverage["strict_24_and_geometry_181"]+=int(long and r["strict"])
    def result(c):
        directional=("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH")
        paired=sum(c[a,b] for a in directional for b in directional)
        opposite=sum(c[a,b] for a in directional for b in directional if a!=b)
        return dict(windows=sum(c.values()),both_directional=paired,opposite=opposite,
                    opposite_rate=opposite/paired if paired else None,
                    different_any=sum(v for (a,b),v in c.items() if a!=b),
                    cells={a:{b:n for (x,b),n in c.items() if x==a} for a in sorted({a for a,b in c})})
    return dict(coverage=dict(coverage),all_cache=result(matrix),strict_24=result(strict_matrix),strict_24_and_geometry_181=result(long_matrix))

def replay(path,f):
    raw=(path/"manifest.json").read_bytes();sha=digest(raw)
    if sha not in KNOWN or KNOWN[sha]!=path.name or sha!=f["manifest_sha256"]:raise ValueError("ONLY_CONSUMED_CAPTURE")
    m=json.loads(raw)
    if m["capture_state"]!="COMPLETE" or any(m[k] is not v for k,v in FLAGS.items() if k!="confirmatory_evidence"):raise ValueError("UNSAFE_MANIFEST")
    def rows():
        total=0
        for s in m["segments"]:
            h=hashlib.sha256();count=0
            with open_segment(path/s["file"],"rb") as stream:
                for line in stream:h.update(line);count+=1;yield json.loads(line)
            if h.hexdigest()!=s["sha256"] or count!=s["records"]:raise ValueError("SEGMENT_CHANGED")
            total+=count
        if total!=m["records"] or (path/"manifest.json").read_bytes()!=raw:raise ValueError("CAPTURE_CHANGED")
    return reconstruir(rows())

def historical(sources):
    counts=defaultdict(Counter);overlap=0
    for s in exclude_overlaps(sources):
        overlap+=s["excluded_overlap"]
        for b,long in windows(s["bars"]):
            for scope in ("ALL","EXISTING_FIVE") if s["asset"] in ASSETS else ("ALL",):
                counts[scope]["contiguous_24"]+=1;counts[scope]["contiguous_181"]+=int(long)
    return dict(sources=len(sources),excluded_overlap_rows=overlap,scopes={k:dict(v) for k,v in counts.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path);p.add_argument("archives",type=Path,nargs="+")
    p.add_argument("--cache",type=Path,required=True);p.add_argument("--captures",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if len(a.archives)!=len(ARCHIVES) or {p.name for p in a.archives}!=set(ARCHIVES):raise ValueError("INCOMPLETE_ARCHIVES")
    inv=json.loads(a.inventory.read_bytes());known={s["manifest_sha256"] for s in inv["sources"] if s["kind"]=="HISTORICAL_M1"}
    hist=historical([s for p in a.archives for s in load(p,known)]);print("M1",hist,flush=True)
    out={};seen=set()
    for p in sorted(a.cache.glob("*.features.json")):
        f,o=verify_pair(p.read_bytes(),p.with_name(p.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(f["manifest_sha256"]);out[f["session"]]=compare(replay(a.captures/f["session"],f),f,o)
        print(f["session"],out[f["session"]],flush=True)
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    with a.output.open("x") as stream:json.dump(dict(status="DEVELOPMENT_ROOT_CAUSE_DIAGNOSTIC_ONLY",**FLAGS,historical=hist,intravela=out),stream,indent=2,allow_nan=False)
if __name__=="__main__":main()
