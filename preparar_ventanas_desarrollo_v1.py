"""Reusable causal research cache, ONLY explicitly consumed complete captures.

Keep feature windows and outcome labels in different files, bound by SHA256.
Do not use this cache as independent evidence or publish its price contents.
"""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
from almacenar_intravela_v2 import verify,open_segment
from auditar_minutos_intravela_v3 import reconstruir
from reconciliar_resultados_intravela_v2 import PrefixContext,later_reference,development_label,REPLAY_FIELDS
from auditar_rechazo_tercios_v1 import KNOWN as FIRST_AVAILABLE,LABELS

# Supplementary known consumed session recovered from the previously uploaded archive.
KNOWN={**FIRST_AVAILABLE,"3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4":"pilot_cc024bbb62914649bc163477aea1eb34"}

FLAGS=dict(authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,confirmatory_evidence=False)


def digest(raw):return hashlib.sha256(raw).hexdigest()


def encode(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def build(path):
    path=Path(path);raw=(path/"manifest.json").read_bytes();sha=digest(raw)
    if sha not in KNOWN or path.name!=KNOWN[sha]:raise ValueError("ONLY_CONSUMED_DEVELOPMENT")
    m=verify(path)
    if json.loads(raw)!=m or m["session"]!=path.name or m["capture_state"]!="COMPLETE" or any(m[k] is not v for k,v in FLAGS.items() if k!="confirmatory_evidence"):
        raise ValueError("UNSAFE_MANIFEST")
    rows=[]
    for seg in m["segments"]:
        h=hashlib.sha256()
        with open_segment(path/seg["file"],"rb") as f:
            for line in f:h.update(line);rows.append(json.loads(line))
        if h.hexdigest()!=seg["sha256"]:raise ValueError("SEGMENT_CHANGED")
    if not rows or len(rows)!=m["records"] or any("processing_perf" not in r for r in rows):raise ValueError("HIGH_RESOLUTION_REQUIRED")
    for key in ("sequence","received_ns","normalized_ns"):
        values=[r["sequence"] if key=="sequence" else r["processing_perf"][key] for r in rows]
        if any(b<a or (key=="sequence" and b==a) for a,b in zip(values,values[1:])):raise ValueError("INVALID_REPLAY_ORDER")
    by_seq={r["sequence"]:r for r in rows};groups=defaultdict(list)
    for r in rows:
        if r["channel"]=="candles-generated":groups[r["asset"]].append(r)
    features=[];outcomes=[];coverage=Counter()
    for asset,bars in sorted(reconstruir(rows,quote_metadata=True).items()):
        obs=groups[asset];ctx=PrefixContext(obs);received=[r["processing_perf"]["received_ns"] for r in obs]
        for j in range(24,len(bars)):
            history,target=bars[j-24:j],bars[j]
            if any(b["from"]-a["from"]!=60 for a,b in zip(history,history[1:]+[target])):continue
            coverage["windows"]+=1
            if not target.get("entry_observation"):continue
            seq=target["entry_observation"]["sequence"];entry=by_seq[seq];perf=entry["processing_perf"]
            status,h=ctx.context(history,seq,perf["normalized_ns"]);coverage["normalized_"+status]+=1
            if h is None:continue
            rs,rc=ctx.context(history,seq,perf["received_ns"]);coverage["receipt_"+rs]+=1
            strict=rs=="CONTEXT_IDENTICAL"
            if strict and rc!=h:raise ValueError("RECEIPT_CONTEXT_MISMATCH")
            if any(set(v)!=set(REPLAY_FIELDS) for v in h) or h[-1]["end"]!=target["from"]:raise ValueError("FEATURE_TARGET_OVERLAP")
            key=dict(asset=asset,minute=target["from"],sequence=seq)
            features.append(dict(**key,strict=strict,history=h))
            ref=later_reference(obs,received,entry,target["from"],perf["normalized_ns"]+100_000_000)
            label=development_label(ref,target,by_seq,asset,"call")
            outcomes.append(dict(**key,call_label=label))
    if (path/"manifest.json").read_bytes()!=raw:raise ValueError("MANIFEST_CHANGED")
    payload=dict(kind="DEVELOPMENT_CAUSAL_FEATURES_V1",**FLAGS,session=m["session"],manifest_sha256=sha,
                 coverage=dict(coverage),windows=features)
    label_payload=dict(kind="DEVELOPMENT_DIRECTIONAL_OUTCOMES_V1",**FLAGS,session=m["session"],manifest_sha256=sha,
                       features_sha256=digest(encode(payload)),budget_ms=100,windows=outcomes)
    return payload,label_payload


def verify_pair(fraw,oraw):
    f=json.loads(fraw);o=json.loads(oraw)
    if f["kind"]!="DEVELOPMENT_CAUSAL_FEATURES_V1" or o["kind"]!="DEVELOPMENT_DIRECTIONAL_OUTCOMES_V1" or o["budget_ms"]!=100:
        raise ValueError("WRONG_CACHE_KIND")
    if any(x.get(k) is not v for x in (f,o) for k,v in FLAGS.items()):raise ValueError("UNSAFE_CACHE")
    sha=f["manifest_sha256"]
    if sha not in KNOWN or f["session"]!=KNOWN[sha] or any(o[k]!=f[k] for k in ("session","manifest_sha256")):
        raise ValueError("UNCONSUMED_CACHE")
    if digest(fraw)!=o["features_sha256"]:raise ValueError("FEATURE_DIGEST_MISMATCH")
    def identity(row):return row["asset"],row["minute"],row["sequence"]
    a={identity(r):r for r in f["windows"]};b={identity(r):r for r in o["windows"]}
    if (len(a)!=len(f["windows"]) or len(b)!=len(o["windows"]) or set(a)!=set(b)
        or len({(asset,minute) for asset,minute,_ in a})!=len(a)
        or len({seq for _,_,seq in a})!=len(a)):
        raise ValueError("CACHE_WINDOW_MISMATCH")
    if type(f["coverage"]["windows"]) is not int or f["coverage"]["windows"]<len(a):
        raise ValueError("CACHE_DENOMINATOR_MISMATCH")
    for r in a.values():
        if (set(r)!={"asset","minute","sequence","strict","history"} or type(r["strict"]) is not bool
            or type(r["minute"]) is not int or r["minute"]%60 or len(r["history"])!=24
            or any(set(v)!=set(REPLAY_FIELDS) for v in r["history"])
            or any(v["from"]!=r["minute"]-(24-i)*60 or v["end"]!=v["from"]+60 for i,v in enumerate(r["history"]))):
            raise ValueError("FEATURE_TARGET_OVERLAP_OR_SCHEMA")
    if any(set(r)!={"asset","minute","sequence","call_label"} or r["call_label"] not in LABELS for r in b.values()):
        raise ValueError("OUTCOME_SCHEMA")
    return f,b


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("captures",type=Path,nargs="+");p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();a.output.mkdir(exist_ok=False)
    for path in a.captures:
        f,o=build(path)
        with (a.output/(path.name+".features.json")).open("xb") as out:out.write(encode(f))
        with (a.output/(path.name+".outcomes.json")).open("xb") as out:out.write(encode(o))
        print(path.name,f["coverage"],flush=True)

if __name__=="__main__":main()
