"""Development-only paired path versus closed candle, frozen before replay.

One primary direction: last 30 seconds of last closed minute, versus whole
body on identical available nonzero windows. Secondary: agreement only,
with all simultaneous candidates vetoed. No parameter search or broker.
"""
import argparse, hashlib, json
from collections import Counter, defaultdict
from pathlib import Path
from math import isfinite
from almacenar_intravela_v2 import open_segment
from preparar_ventanas_desarrollo_v1 import KNOWN, FLAGS, verify_pair, digest
from auditar_aceptacion_estructura_v1 import orient
from auditar_rechazo_tercios_v1 import label_summary

RULE = dict(path="60_BOUNDARY_SECONDS_STRICTLY_BEFORE_RECEIPT",
            primary="SIGN_LAST_CLOSE_MINUS_SECOND_29_CLOSE",
            comparator="SIGN_LAST_CLOSE_MINUS_FIRST_OPEN",
            paired="BOTH_NONZERO_SAME_WINDOWS",
            secondary="AGREEMENT_ONLY_VETO_ALL_SAME_MINUTE",
            budget_ms=100, minimum_coverage=.05, target_rate=.60)

def sign(x):
    return (x>0)-(x<0)

def seconds_path(groups, bar, seq, cutoff):
    """Reconstruct only the as-of prefix, reject absent/ambiguous seconds."""
    values=[]
    for t in range(bar["from"],bar["end"]):
        updates=[x for x in groups.get(t,()) if x[1]<seq and x[2]<cutoff]
        boundary=[x for x in updates if x[0]>=(t+1)*10**9]
        if not boundary or len({x[3:] for x in boundary})!=1:
            return None
        final=max(boundary,key=lambda x:(x[0],x[1]))
        o,h,l,z=final[3:]
        if any(x[1]>=final[1] or x[3]!=o or x[4]>h or x[5]<l
               for x in updates if x[0]<(t+1)*10**9):
            return None
        values.append((o,h,l,z))
    if len(values)!=60:return None
    if (values[0][0],max(x[1] for x in values),min(x[2] for x in values),values[-1][3])!=tuple(bar[k] for k in ("open","high","low","close")):
        return None
    return values

def directions(values):
    if len(values)!=60:raise ValueError("NEED_60_SECONDS")
    return sign(values[-1][3]-values[0][0]),sign(values[-1][3]-values[29][3])

def read_prefixes(path,f):
    raw=(path/"manifest.json").read_bytes()
    sha=digest(raw)
    if sha not in KNOWN or path.name!=KNOWN[sha] or f["manifest_sha256"]!=sha:
        raise ValueError("ONLY_CONSUMED_MANIFEST")
    m=json.loads(raw)
    if m["capture_state"]!="COMPLETE" or m["session"]!=f["session"] or any(m[k] is not v for k,v in FLAGS.items() if k!="confirmatory_evidence"):
        raise ValueError("UNSAFE_MANIFEST")
    needed={(r["asset"],r["minute"]-60) for r in f["windows"] if r["strict"]}
    seqs={r["sequence"] for r in f["windows"]}
    groups=defaultdict(lambda:defaultdict(list)); entries={}; total=0; last=(0,-1,-1)
    for s in m["segments"]:
        h=hashlib.sha256();count=0
        with open_segment(path/s["file"],"rb") as stream:
            for line in stream:
                h.update(line);count+=1
                r=json.loads(line); p=r["processing_perf"]; seq=r["sequence"]
                cur=(seq,p["received_ns"],p["normalized_ns"])
                if seq<=last[0] or cur[1]<last[1] or cur[2]<last[2] or not cur[1]<=p["dequeued_ns"]<=cur[2]:
                    raise ValueError("INVALID_REPLAY_ORDER")
                last=cur
                if seq in seqs:
                    entries[seq]=(r["asset"],cur[1])
                if r["channel"]!="candles-generated":continue
                q=r["quality"]; c=r["payload"].get("candles",{}).get("1")
                if not isinstance(c,dict):continue
                t=c.get("from"); e=q["event_ns_candidate"]
                if type(t) is not int or c.get("to")!=t+1 or type(e) is not int or not t*10**9<=e<(t+2)*10**9:continue
                k=(r["asset"],t//60*60)
                if k not in needed or q.get("out_of_order") or q.get("duplicate_in_cache"):continue
                vals=tuple(float(v) for v in (c["open"],c["max"],c["min"],r["payload"]["value"]))
                o,hi,lo,z=vals
                if all(isfinite(v) and v>0 for v in vals) and lo<=min(o,z)<=max(o,z)<=hi:
                    groups[k][t].append((e,seq,cur[2],*vals))
        if h.hexdigest()!=s["sha256"] or count!=s["records"]:raise ValueError("SEGMENT_CHANGED")
        total+=count
    if total!=m["records"] or set(entries)!=seqs or (path/"manifest.json").read_bytes()!=raw:raise ValueError("CAPTURE_CHANGED")
    return groups,entries

def evaluate(f,out,groups,entries):
    counts=Counter(); dual=Counter(); paired=Counter(); agreement=[]
    for r in f["windows"]:
        counts["cached"]+=1
        if not r["strict"]:continue
        counts["strict_receipt"]+=1
        asset,cutoff=entries[r["sequence"]]
        if asset!=r["asset"]:raise ValueError("ENTRY_ASSET_MISMATCH")
        v=seconds_path(groups[(asset,r["minute"]-60)],r["history"][-1],r["sequence"],cutoff)
        if v is None:continue
        counts["path_verified"]+=1
        b,t=directions(v)
        if not b or not t:
            counts["zero_direction"]+=1
            continue
        counts["paired"]+=1
        label=out[(asset,r["minute"],r["sequence"])]["call_label"]
        lb,lt=[orient(label,"call" if d==1 else "put") for d in (b,t)]
        paired["body_"+lb]+=1; paired["tail_"+lt]+=1
        a=lb=="DIRECTIONAL_MATCH"; c=lt=="DIRECTIONAL_MATCH"
        dual["both" if a and c else "body_only" if a else "tail_only" if c else "neither"]+=1
        if b==t:agreement.append(dict(minute=r["minute"],label=lb))
    collisions=Counter(x["minute"] for x in agreement)
    selected=sorted([x for x in agreement if collisions[x["minute"]]==1],key=lambda x:x["minute"])
    return dict(windows=f["coverage"]["windows"],counts=dict(counts),paired=dict(paired),matched_comparison=dict(dual),
                agreement_raw=len(agreement),agreement_unique=label_summary(selected,f["coverage"]["windows"]))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,required=True);p.add_argument("--captures",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();result={};seen=set()
    for fp in sorted(a.cache.glob("*.features.json")):
        f,o=verify_pair(fp.read_bytes(),fp.with_name(fp.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_SESSION")
        seen.add(f["manifest_sha256"])
        groups,entries=read_prefixes(a.captures/f["session"],f)
        result[f["session"]]=evaluate(f,o,groups,entries)
        print(f["session"],json.dumps(result[f["session"]]),flush=True)
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    with a.output.open("x") as stream:json.dump(dict(status="DEVELOPMENT_ONLY",**FLAGS,rule=RULE,sessions=result),stream,indent=2,allow_nan=False)
if __name__=="__main__":main()
