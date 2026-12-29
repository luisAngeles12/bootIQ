"""Recognize exact older aggregate pilot/failure schemas without copying prices.

Checks only metadata and links to previously inventoried manifests. Timing
samples are monotonic duration measurements, not UTC. No certification.
"""
import argparse
import json
from collections import Counter
from math import isfinite
from pathlib import Path
import re,zipfile
from revisar_bloqueos_captura_v1 import digest,locate
from revisar_formatos_legado_v1 import read_file,read_member,inspect_zip,MAX_MANIFEST,source_session
from auditar_metadatos_temporales_semanticos_v1 import FLAGS,QFLAGS,safe_json,require_flags
from conciliar_revision_semantica_v1 import check
from revisar_inventario_pendiente_v1 import safe_relative,PILOT

ASSETS={"AUDUSD-OTC","EURUSD-OTC","GBPUSD-OTC","USDINR-OTC","USDJPY-OTC"}
SIZES={f"size_{n}" for n in (1,5,10,15,30,60)}
LIMITS=[.1,.5,1,5,10,50,100,250,500,1000,5000,10000,None]
TIMINGS={"callback_entry_gap","enqueue","monitor_interval","monitor_schedule_late","normalize","original_handler","queue_wait","session_check","writer_append","writer_finish"}
ACTIVITY_LIMITS=["Same process, separate thread; not independent of GIL or OS scheduling",
                 "CPU percentage may exceed 100 on multiple cores","Scheduler delay does not identify network or server causes"]
PILOT_LIMITS=["Availability pilot only; not evidence of continuous ticks, synchronization or predictive edge"]

def exact(obj,keys):
    if not isinstance(obj,dict) or set(obj)!=set(keys):raise ValueError("UNRECOGNIZED_SCHEMA")
def count(v):
    if type(v) is not int or v<0:raise ValueError("INVALID_COUNT")
    return v
def number(v):
    if type(v) not in (int,float) or not isfinite(v) or v<0:raise ValueError("INVALID_NUMBER")
    return v

def timing(d):
    if not isinstance(d,dict) or not set(d)<=TIMINGS:raise ValueError("UNRECOGNIZED_TIMING")
    for x in d.values():
        exact(x,("bucket_counts","bucket_upper_ms","count","max_ms","mean_ms","slow_count","slow_samples","slow_samples_truncated"))
        buckets=x["bucket_counts"];n=count(x["count"]);slow=count(x["slow_count"]);samples=x["slow_samples"]
        if x["bucket_upper_ms"]!=LIMITS or not isinstance(buckets,list) or len(buckets)!=len(LIMITS) or sum(map(count,buckets))!=n:
            raise ValueError("BUCKET_MISMATCH")
        if slow!=sum(buckets[10:]) or number(x["mean_ms"])>number(x["max_ms"]) or not isinstance(samples,list) or len(samples)!=min(slow,128) or x["slow_samples_truncated"] is not (slow>128):
            raise ValueError("TIMING_SUMMARY_MISMATCH")
        for s in samples:
            exact(s,("start_ns","end_ns","sequence"))
            if count(s["end_ns"])-count(s["start_ns"])<=1000000000:raise ValueError("INVALID_SLOW_SAMPLE")
            if s["sequence"] is not None:count(s["sequence"])

def activity(x):
    exact(x,("cpu_percent_one_core","cpu_seconds","elapsed_seconds","error","interval_seconds","limitations","samples"))
    if x["limitations"]!=ACTIVITY_LIMITS or x["error"] is not None:raise ValueError("UNRECOGNIZED_ACTIVITY")
    for k in ("cpu_percent_one_core","cpu_seconds","elapsed_seconds","interval_seconds"):number(x[k])
    count(x["samples"])

def queue(x):
    if set(x) not in ({"accepted","ignored","written","highwater"},{"accepted","ignored","written","highwater","large_catalog_ignored"}):raise ValueError("UNRECOGNIZED_QUEUE")
    for v in x.values():count(v)
    if x["accepted"]!=x["ignored"]+x["written"]:raise ValueError("QUEUE_MISMATCH")

def check_accepted(d,session,known):
    required=set(FLAGS)|{"activity","annotation","assets","balance_final","balance_final_error","balance_initial","bytes","compression","initial_balance_source","limitations","manifest_sha256","queue","reasons","records","segments","session","status","stored_bytes","timesync","timing","units"}
    if set(d) not in (required,required|{"deep_context","requested_seconds"}):raise ValueError("UNRECOGNIZED_ACCEPTED_SCHEMA")
    if d["status"]!="PILOT_ACCEPTED" or d["reasons"]!=[] or d["limitations"]!=PILOT_LIMITS or d["balance_final_error"] is not None or d["initial_balance_source"] not in ("connection_bootstrap","fresh_query") or d["compression"] not in ("gzip","none",None):
        raise ValueError("UNRECOGNIZED_ACCEPTED_STATUS")
    if "deep_context" in d and (d["deep_context"] is not True or not 3601<=count(d["requested_seconds"])<=14400):raise ValueError("INVALID_DEEP_CONTEXT")
    if number(d["balance_initial"])!=number(d["balance_final"]):raise ValueError("BALANCE_MISMATCH")
    s=known.get(d["manifest_sha256"])
    if not s or s["kind"]!="SEALED_INTRAVELA_DEVELOPMENT" or source_session(s)!=session or count(d["records"])!=s["records"]:raise ValueError("MANIFEST_LINK_MISMATCH")
    n=s["records"]
    for k in ("bytes","stored_bytes","segments","timesync"):count(d[k])
    if not d["segments"] or not d["timesync"] or not d["bytes"] or not d["stored_bytes"]:raise ValueError("INVALID_CAPTURE_COUNTS")
    exact(d["assets"],ASSETS);messages=0
    for a in d["assets"].values():
        exact(a,SIZES|{"messages"});m=count(a["messages"]);messages+=m
        if not m or any(not 0<count(a[k])<=m for k in SIZES):raise ValueError("ASSET_COUNT_MISMATCH")
    if messages+d["timesync"]!=n:raise ValueError("CHANNEL_COUNT_MISMATCH")
    units=d["units"]
    if not isinstance(units,dict) or not set(units)<={"s","ms","us","ns","None"} or sum(map(count,units.values()))!=n:raise ValueError("UNIT_COUNT_MISMATCH")
    a=d["annotation"];exact(a,("authorizes_learning","authorizes_trades","capacity","counts","deduplication_scope","session","timestamp_status"))
    if a["authorizes_learning"] is not False or a["authorizes_trades"] is not False or a["session"]!=session or a["deduplication_scope"]!="bounded session cache; no records removed" or a["timestamp_status"]!="plausibility only; not verified latency":raise ValueError("ANNOTATION_MISMATCH")
    count(a["capacity"])
    c=a["counts"]
    if not isinstance(c,dict) or any(not re.fullmatch(r"(?:records|cache_evictions|duplicate_in_cache|out_of_order|unresolved_timestamp|unit:(?:candles-generated|timeSync):(?:s|ms|us|ns|None))",k) for k in c):raise ValueError("UNKNOWN_ANNOTATION_COUNTS")
    for v in c.values():count(v)
    if c.get("records")!=n:raise ValueError("ANNOTATION_COUNT_MISMATCH")
    queue(d["queue"])
    if d["queue"]["written"]!=n:raise ValueError("WRITE_COUNT_MISMATCH")
    activity(d["activity"]);timing(d["timing"])
    return dict(semantic_status="AGGREGATE_ACCEPTED_PILOT_METADATA_VERIFIED",referenced_manifest_sha256=d["manifest_sha256"],referenced_records=n)

def check_failure(d,session,known):
    exact(d,set(FLAGS)|{"accepted","activity","consumer_alive","highwater","ignored","reason","session","status","timing","written"})
    if d["status"]!="CAPTURE_INTERRUPTED" or d["consumer_alive"] is not False or d["reason"] not in ("CAPTURE_PROCESS_GAP","SESSION_LOST"):raise ValueError("UNRECOGNIZED_FAILURE_STATUS")
    queue({k:d[k] for k in ("accepted","ignored","written","highwater")})
    matches=[(h,s) for h,s in known.items() if s["kind"]=="LOCAL_SEALED_PREFIX" and source_session(s)==session and s["records"]==d["written"]]
    if len(matches)!=1:raise ValueError("PREFIX_LINK_MISMATCH")
    activity(d["activity"]);timing(d["timing"])
    return dict(semantic_status="AGGREGATE_INTERRUPTION_METADATA_VERIFIED",referenced_manifest_sha256=matches[0][0],referenced_records=d["written"])

def inspect(raw,path,sha,known):
    if digest(raw)!=sha:raise ValueError("PREVIOUS_BYTES_CHANGED")
    d=safe_json(raw);require_flags(d);p=safe_relative(path)
    suffix="_audit.json" if p.name.endswith("_audit.json") else "_failure.json"
    if not p.name.endswith(suffix) or not PILOT.fullmatch(p.name.removesuffix(suffix)) or d.get("session")!=p.name.removesuffix(suffix):
        raise ValueError("SESSION_MISMATCH")
    result=check_accepted(d,d["session"],known) if suffix=="_audit.json" else check_failure(d,d["session"],known)
    return dict(**result,sha256=sha,additional_market_records=0)

def run(inv_raw,clock_raw,local_raw,root=None,archives=()):
    prior=check(inv_raw,clock_raw,local_raw)
    inv=safe_json(inv_raw);c=safe_json(clock_raw);r=safe_json(local_raw)
    known={s["manifest_sha256"]:s for s in inv["sources"]}
    observed={v["path"]:v["sha256"] for v in c["json_review"]}
    pending=[x for x in r["review"] if x["semantic_status"]=="REVIEW_REQUIRED" and x["original_reason"]=="UNPARSED_RESEARCH_ARTIFACT" and x["path"].endswith(("_audit.json","_failure.json")) and x["path"] in observed]
    copies={}
    for zpath in archives:
        inspect_zip(Path(zpath),known,set(observed.values()))
        with zipfile.ZipFile(zpath) as z:
            for info in z.infolist():
                if not info.is_dir() and info.filename in observed and info.filename.endswith(("_audit.json","_failure.json")):
                    copies[info.filename]=read_member(z,info,MAX_MANIFEST)
    out=[]
    for x in pending:
        p=x["path"];res=dict(path=p,semantic_status="REVIEW_REQUIRED")
        try:
            raw=read_file(locate(Path(root),p),MAX_MANIFEST) if root is not None else copies[p]
            res.update(inspect(raw,p,observed[p],known))
        except (OSError,KeyError,ValueError,TypeError,OverflowError,RecursionError,UnicodeError) as exc:
            res["diagnostic"]=str(exc) if isinstance(exc,ValueError) and re.fullmatch("[A-Z_]+",str(exc)) else "BYTES_OR_SCHEMA_UNAVAILABLE"
        out.append(res)
    verified=sum(x["semantic_status"]!="REVIEW_REQUIRED" for x in out)
    return dict(status="PILOT_AGGREGATE_METADATA_REVIEW_ONLY",**QFLAGS,input_sha256=prior["input_sha256"],
                previous_reported_verified=prior["verified_metadata_reported"],additional_metadata_verified=verified,
                total_metadata_reported_or_verified=prior["verified_metadata_reported"]+verified,
                remaining_semantic_review=prior["remaining_semantic_review"]-verified,formal_inventory_review=prior["formal_inventory_review"],
                additional_market_records=0,counts=dict(Counter(x["semantic_status"] for x in out)),review=out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("inventory","clocks","local_report"):p.add_argument(k,type=Path)
    p.add_argument("--root",type=Path);p.add_argument("--archives",type=Path,nargs="*",default=[])
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if a.root is None and not a.archives:p.error("Original root or archives required")
    r=run(a.inventory.read_bytes(),a.clocks.read_bytes(),a.local_report.read_bytes(),a.root,a.archives)
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k!="review"},indent=2))

if __name__=="__main__":main()
