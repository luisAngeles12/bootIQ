"""Narrow semantic review of exact previously observed metadata bytes.

No prices, credentials or broker calls. Do not treat monotonic telemetry
start_ns/end_ns as epoch timestamps. Keep global certification false.
"""
import argparse
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
import re
import zipfile
from revisar_inventario_pendiente_v1 import safe_relative,PILOT,SUPERVISOR,SHA
from revisar_bloqueos_captura_v1 import digest,locate
from revisar_formatos_legado_v1 import read_file,read_member,MAX_MANIFEST,inspect_zip
from inventariar_fuentes_reversion_v1 import MIN_SEC,MAX_SEC,NS

FLAGS=dict(authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)
QFLAGS=dict(**FLAGS,confirmatory_evidence=False,global_boundary_certified=False)
OUTCOMES={"ACCEPTED","STOP_LOCK_PRESENT","STOP_UNVERIFIED","RETRY_CONNECTION_LOST","STOP_TIMEOUT",
          "STOP_TOTAL_TIMEOUT","STOP_LAUNCH_FAILURE","STOP_INTERRUPTED"}
TERMINAL=(OUTCOMES-{"RETRY_CONNECTION_LOST"})|{"RETRY_LIMIT"}

def safe_json(raw):
    def unique(pairs):
        o={}
        for k,v in pairs:
            if k in o:raise ValueError("DUPLICATE_KEY")
            o[k]=v
        return o
    def bad(_):raise ValueError("NONFINITE_JSON")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=bad)

def require_flags(obj,flags=FLAGS):
    if not isinstance(obj,dict) or any(obj.get(k) is not v for k,v in flags.items()):raise ValueError("UNSAFE_FLAGS")

def stamp(x,scale=NS):
    if type(x) is not int or not MIN_SEC*scale<=x<MAX_SEC*scale:raise ValueError("INVALID_EPOCH")
    return x

def supervisor(obj,path):
    require_flags(obj)
    p=safe_relative(path)
    if p.name!="supervisor.json" or not SUPERVISOR.fullmatch(p.parent.name):raise ValueError("INVALID_SUPERVISOR_PATH")
    if set(obj)!=set(FLAGS)|{"status","attempts"}:raise ValueError("UNKNOWN_SUPERVISOR_SCHEMA")
    state=obj["status"];history=obj["attempts"]
    if state not in TERMINAL or not isinstance(history,list) or len(history)>5:raise ValueError("NONTERMINAL_OR_UNKNOWN_SUPERVISOR")
    previous=0;bounds=[]
    for i,a in enumerate(history,1):
        required={"attempt","directory","started_ns","ended_ns","outcome"}
        if not isinstance(a,dict) or not required<=set(a)<=required|{"returncode","retry_delay_seconds"}:raise ValueError("UNKNOWN_ATTEMPT_SCHEMA")
        if type(a["attempt"]) is not int or a["attempt"]!=i or a["directory"]!=f"attempt_{i:02d}":raise ValueError("INVALID_ATTEMPT_IDENTITY")
        start=stamp(a["started_ns"]);end=stamp(a["ended_ns"]);outcome=a["outcome"]
        if start<previous or end<start or outcome not in OUTCOMES:raise ValueError("INVALID_ATTEMPT_CHRONOLOGY")
        if "returncode" in a and type(a["returncode"]) is not int:raise ValueError("INVALID_RETURNCODE")
        if outcome=="ACCEPTED" and a.get("returncode")!=0:raise ValueError("ACCEPTED_NONZERO")
        if "retry_delay_seconds" in a and (outcome!="RETRY_CONNECTION_LOST" or type(a["retry_delay_seconds"]) is not int or a["retry_delay_seconds"]!=min(30,5*2**(i-1))):raise ValueError("INVALID_RETRY")
        if i<len(history) and (outcome!="RETRY_CONNECTION_LOST" or "retry_delay_seconds" not in a):raise ValueError("ATTEMPT_AFTER_TERMINAL")
        previous=end;bounds.extend((start,end))
    final=history[-1]["outcome"] if history else None
    if state!=final and not (state in ("STOP_TOTAL_TIMEOUT","STOP_INTERRUPTED","RETRY_LIMIT") and final in (None,"RETRY_CONNECTION_LOST")):
        raise ValueError("TERMINAL_STATUS_MISMATCH")
    if state=="RETRY_LIMIT" and not history:raise ValueError("EMPTY_RETRY_LIMIT")
    return dict(semantic_status="TERMINAL_SUPERVISOR_METADATA_VERIFIED",attempts=len(history),
                max_operational_timestamp_ns=max(bounds,default=None),market_records_claimed=0)

def failed_audit(obj,path):
    require_flags(obj)
    p=safe_relative(path);session=p.name.removesuffix("_audit.json")
    if not PILOT.fullmatch(session) or not p.name.endswith("_audit.json") or obj.get("session")!=session:
        raise ValueError("AUDIT_SESSION_MISMATCH")
    if set(obj)!=set(FLAGS)|{"status","session","error_type"} or obj["status"]!="PILOT_FAILED" or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}",obj["error_type"]):
        raise ValueError("UNKNOWN_FAILED_AUDIT_SCHEMA")
    return dict(semantic_status="FAILED_AUDIT_METADATA_VERIFIED",max_operational_timestamp_ns=None,market_records_claimed=0)

def quarantine_plan(obj,path,known):
    require_flags(obj,QFLAGS)
    p=safe_relative(path)
    keys={"capture_seconds","capture_timeout","code_sha256","created_at","prior_manifest_sha256","prior_max_timestamp_ns","protocol","slot"}
    if p.name!="plan.json" or p.parent.name not in ("data_intravela_cuarentena_v1","data_intravela_cuarentena_v2") or set(obj)!=set(QFLAGS)|keys:
        raise ValueError("UNKNOWN_QUARANTINE_PLAN_SCHEMA")
    if obj["protocol"]!="EXPLORATORY_QUARANTINE_V1" or type(obj["capture_seconds"]) is not int or obj["capture_seconds"]!=14400 or type(obj["capture_timeout"]) is not int or obj["capture_timeout"]!=15000:
        raise ValueError("UNKNOWN_QUARANTINE_PROTOCOL")
    hashes=obj["prior_manifest_sha256"];code=obj["code_sha256"]
    if not isinstance(hashes,list) or not hashes or any(not isinstance(x,str) or not SHA.fullmatch(x) for x in hashes) or len(set(hashes))!=len(hashes) or not set(hashes)<=set(known):
        raise ValueError("UNRECOGNIZED_PRIOR_MANIFEST")
    if not isinstance(code,dict) or not code or any((not re.fullmatch(r"[A-Za-z0-9_]+\.py",k) and k not in ("inventario-complementariedad-reportado.json","inventario-complementariedad-visible.json")) or not isinstance(v,str) or not SHA.fullmatch(v) for k,v in code.items()):
        raise ValueError("UNRECOGNIZED_CODE_REFERENCE")
    prior=stamp(obj["prior_max_timestamp_ns"]);slot=obj["slot"];created=stamp(obj["created_at"],1)
    if not isinstance(slot,dict) or set(slot)!={"day","start","end"}:raise ValueError("UNKNOWN_SLOT_SCHEMA")
    start=stamp(slot["start"],1);end=stamp(slot["end"],1)
    if (end-start!=21600 or not start<=created<=start+600 or prior>=start*NS or
        slot["day"]!=datetime.fromtimestamp(start,timezone.utc).date().isoformat() or
        prior!=max(known[h]["max_timestamp_ns"] for h in hashes)):
        raise ValueError("QUARANTINE_CHRONOLOGY_MISMATCH")
    return dict(semantic_status="QUARANTINE_PLAN_METADATA_VERIFIED",max_operational_timestamp_ns=end*NS,market_records_claimed=0)

def inspect(raw,path,h,known):
    if digest(raw)!=h:raise ValueError("PREVIOUS_BYTES_CHANGED")
    obj=safe_json(raw)
    if path.endswith("/supervisor.json"):return supervisor(obj,path)
    if path.endswith("_audit.json"):return failed_audit(obj,path)
    if path.endswith("/plan.json"):return quarantine_plan(obj,path,known)
    raise ValueError("UNSUPPORTED_SCHEMA")

def supported(path):
    return path.endswith(("/supervisor.json","_audit.json","/plan.json"))

def run(inventory_raw,clock_raw,root=None,archives=()):
    inv=safe_json(inventory_raw);clocks=safe_json(clock_raw);require_flags(inv);require_flags(clocks)
    if inv.get("global_boundary_certified") is not False or clocks.get("global_boundary_certified") is not False or clocks.get("status")!="CLOCK_OBSERVATION_ONLY":
        raise ValueError("UNSAFE_INPUT")
    if clocks["input_sha256"]["inventory"]!=digest(inventory_raw):raise ValueError("INVENTORY_CLOCK_HASH_MISMATCH")
    known={s["manifest_sha256"]:s for s in inv["sources"]}
    if len(known)!=len(inv["sources"]):raise ValueError("DUPLICATE_SOURCE")
    review={r["path"]:r["reason"] for r in inv["review"]}
    if len(review)!=len(inv["review"]) or len(review)!=inv["needs_review_count"]:raise ValueError("REVIEW_SET_MISMATCH")
    observed={r["path"]:r["sha256"] for r in clocks["json_review"] if r["inspection"]=="JSON_CLOCK_FIELDS_OBSERVED_ONLY"}
    if len(observed)!=len(clocks["json_review"]) or not set(observed)<=set(review) or any(not SHA.fullmatch(h) for h in observed.values()):
        raise ValueError("CLOCK_REVIEW_SET_MISMATCH")
    by_hash={}
    for path,h in observed.items():by_hash.setdefault(h,[]).append(path)
    copies={}
    for archive in archives:
        archive=Path(archive)
        # Existing package checker establishes bounded safe ZIP layout first.
        inspect_zip(archive,known,set(observed.values()))
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                if info.is_dir() or not supported("/"+info.filename):continue
                raw=read_member(z,info,MAX_MANIFEST)
                for path in by_hash.get(digest(raw),[]):
                    if supported(path) and (info.filename==path or (info.filename=="plan.json" and path.endswith("/plan.json"))):
                        copies[path]=raw
    rows=[]
    for path,reason in review.items():
        r=dict(path=path,original_reason=reason,semantic_status="REVIEW_REQUIRED")
        if reason=="UNPARSED_RESEARCH_ARTIFACT" and supported(path) and path in observed:
            try:
                raw=read_file(locate(Path(root),path),MAX_MANIFEST) if root is not None else copies[path]
                r.update(inspect(raw,path,observed[path],known),sha256=observed[path])
            except (OSError,KeyError,ValueError,TypeError,OverflowError,RecursionError,UnicodeError) as e:
                r["diagnostic"]=str(e) if isinstance(e,ValueError) and re.fullmatch("[A-Z_]+",str(e)) else "BYTES_OR_SCHEMA_UNAVAILABLE"
        rows.append(r)
    verified=[r for r in rows if r["semantic_status"]!="REVIEW_REQUIRED"]
    previous_bounds=[inv["max_timestamp_ns"]]
    for r in clocks["json_review"]+clocks["legacy_clock_review"]:
        for k in ("max_explicit_timestamp_ns","conditional_naive_upper_ns","max_run_id_timestamp_ns","conditional_m1_bucket_end_ns"):
            if r.get(k) is not None:previous_bounds.append(stamp(r[k]))
    new_bounds=[r["max_operational_timestamp_ns"] for r in verified if r["max_operational_timestamp_ns"] is not None]
    return dict(status="PARTIAL_SEMANTIC_REVIEW_ONLY",**QFLAGS,input_sha256=dict(inventory=digest(inventory_raw),clocks=digest(clock_raw)),
                known_market_max_ns=inv["max_timestamp_ns"],observed_or_conditional_clock_max_ns=max(previous_bounds+new_bounds),
                original_review_count=len(rows),verified_metadata_count=len(verified),remaining_semantic_review_count=len(rows)-len(verified),
                formal_inventory_review_count=len(rows),global_boundary_certified_reason="ORIGINAL_SCOPE_AND_UNRESOLVED_MARKET_BYTES_NOT_CERTIFIED",
                counts=dict(Counter(r["semantic_status"] for r in rows)),review=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("inventory",type=Path);p.add_argument("clocks",type=Path)
    p.add_argument("--root",type=Path);p.add_argument("--archives",nargs="*",type=Path,default=[])
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if a.root is None and not a.archives:p.error("Supply original root or archives")
    r=run(a.inventory.read_bytes(),a.clocks.read_bytes(),a.root,a.archives)
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k!="review"},indent=2))

if __name__=="__main__":main()
