"""Reconcile local semantic metadata report with original inventory/clock hashes.

This verifies report consistency, NOT independently the original local bytes.
No authorization, no certification, no evaluation.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from revisar_bloqueos_captura_v1 import digest
from revisar_inventario_pendiente_v1 import safe_relative,PILOT,SUPERVISOR,SHA
from auditar_metadatos_temporales_semanticos_v1 import QFLAGS,FLAGS,require_flags,safe_json,stamp

TYPES={"TERMINAL_SUPERVISOR_METADATA_VERIFIED","FAILED_AUDIT_METADATA_VERIFIED","QUARANTINE_PLAN_METADATA_VERIFIED"}

def check(inventory_raw,clock_raw,report_raw,archive_raw=None):
    i,c,r=map(safe_json,(inventory_raw,clock_raw,report_raw))
    require_flags(i);require_flags(c);require_flags(r,QFLAGS)
    if i.get("global_boundary_certified") is not False or c.get("global_boundary_certified") is not False or c.get("status")!="CLOCK_OBSERVATION_ONLY" or r.get("status")!="PARTIAL_SEMANTIC_REVIEW_ONLY":
        raise ValueError("UNSAFE_INPUT")
    hashes={"inventory":digest(inventory_raw),"clocks":digest(clock_raw)}
    if c["input_sha256"]["inventory"]!=hashes["inventory"] or r["input_sha256"]!=hashes:
        raise ValueError("INPUT_HASH_MISMATCH")
    orig=[(x["path"],x["reason"]) for x in i["review"]]
    got=[(x["path"],x["original_reason"]) for x in r["review"]]
    if orig!=got or len({p for p,_ in orig})!=len(orig) or len(orig)!=i["needs_review_count"]:
        raise ValueError("REVIEW_SET_MISMATCH")
    if any(r[k]!=len(orig) or type(r[k]) is not int for k in ("formal_inventory_review_count","original_review_count")):
        raise ValueError("REVIEW_COUNT_MISMATCH")
    observed={x["path"]:x["sha256"] for x in c["json_review"] if x["inspection"]=="JSON_CLOCK_FIELDS_OBSERVED_ONLY"}
    if len(observed)!=len(c["json_review"]):raise ValueError("CLOCK_HASH_SET_MISMATCH")
    bounds=[stamp(i["max_timestamp_ns"])]
    if r["known_market_max_ns"]!=bounds[0] or max(stamp(s["max_timestamp_ns"]) for s in i["sources"])!=bounds[0]:
        raise ValueError("MARKET_BOUNDARY_MISMATCH")
    for x in c["json_review"]+c["legacy_clock_review"]:
        for k in ("max_explicit_timestamp_ns","conditional_naive_upper_ns","max_run_id_timestamp_ns","conditional_m1_bucket_end_ns"):
            if x.get(k) is not None:bounds.append(stamp(x[k]))
    verified={}
    for x in r["review"]:
        state=x["semantic_status"];p=safe_relative(x["path"])
        if state=="REVIEW_REQUIRED":
            if not set(x)<={"path","original_reason","semantic_status","diagnostic"}:raise ValueError("UNEXPECTED_PENDING_FIELDS")
            continue
        common={"path","original_reason","semantic_status","max_operational_timestamp_ns","market_records_claimed","sha256"}
        if state not in TYPES or set(x)!=common|({"attempts"} if state=="TERMINAL_SUPERVISOR_METADATA_VERIFIED" else set()):
            raise ValueError("UNKNOWN_VERDICT")
        if x["original_reason"]!="UNPARSED_RESEARCH_ARTIFACT" or observed.get(x["path"])!=x["sha256"] or not SHA.fullmatch(x["sha256"]):
            raise ValueError("VERDICT_NOT_BOUND_TO_ORIGINAL")
        if type(x["market_records_claimed"]) is not int or x["market_records_claimed"]!=0:raise ValueError("MARKET_DATA_CLAIM")
        t=x["max_operational_timestamp_ns"]
        if state=="TERMINAL_SUPERVISOR_METADATA_VERIFIED":
            if p.name!="supervisor.json" or not SUPERVISOR.fullmatch(p.parent.name) or type(x["attempts"]) is not int or not 0<=x["attempts"]<=5 or (t is None)!=(x["attempts"]==0):
                raise ValueError("INVALID_SUPERVISOR_VERDICT")
        elif state=="FAILED_AUDIT_METADATA_VERIFIED":
            if not p.name.endswith("_audit.json") or not PILOT.fullmatch(p.name.removesuffix("_audit.json")) or t is not None:
                raise ValueError("INVALID_FAILED_AUDIT_VERDICT")
        elif p.name!="plan.json" or p.parent.name not in ("data_intravela_cuarentena_v1","data_intravela_cuarentena_v2") or t is None:
            raise ValueError("INVALID_PLAN_VERDICT")
        if t is not None:bounds.append(stamp(t))
        verified[x["path"]]=x
    counts=dict(Counter(x["semantic_status"] for x in r["review"]))
    if r["counts"]!=counts or r["verified_metadata_count"]!=len(verified) or r["remaining_semantic_review_count"]!=len(orig)-len(verified) or r["observed_or_conditional_clock_max_ns"]!=max(bounds):
        raise ValueError("SUMMARY_MISMATCH")
    corroborated=0
    if archive_raw is not None:
        a=safe_json(archive_raw)
        check(inventory_raw,clock_raw,archive_raw)
        for x in a["review"]:
            if x["semantic_status"]!="REVIEW_REQUIRED":
                if verified.get(x["path"])!=x:raise ValueError("ARCHIVE_VERDICT_MISMATCH")
                corroborated+=1
    return dict(status="LOCAL_SEMANTIC_REPORT_RECONCILED_ONLY",**QFLAGS,
                input_sha256=dict(**hashes,local_semantic_report=digest(report_raw)),
                verified_metadata_reported=len(verified),independently_corroborated_archive_verdicts=corroborated,
                remaining_semantic_review=len(orig)-len(verified),formal_inventory_review=len(orig),
                known_market_max_ns=i["max_timestamp_ns"],observed_or_conditional_clock_max_ns=max(bounds),
                counts=counts,remaining_reasons=dict(Counter(x["original_reason"] for x in r["review"] if x["semantic_status"]=="REVIEW_REQUIRED")))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("inventory","clocks","local_report"):p.add_argument(k,type=Path)
    p.add_argument("--archive-report",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    d=check(a.inventory.read_bytes(),a.clocks.read_bytes(),a.local_report.read_bytes(),a.archive_report.read_bytes() if a.archive_report else None)
    with a.output.open("x",encoding="utf-8") as f:json.dump(d,f,indent=2,allow_nan=False)
    print(json.dumps(d,indent=2))

if __name__=="__main__":main()
