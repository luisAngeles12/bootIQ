"""Verify known ZIP packages and quarantine receipts without promoting captures."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
from revisar_formatos_legado_v1 import inspect_zip,read_member,source_session
from revisar_bloqueos_captura_v1 import digest
from inventariar_fuentes_reversion_v1 import MIN_SEC,MAX_SEC,NS

SAFE_FLAGS=dict(authorizes_trades=False,authorizes_learning=False,
                confirmatory_evidence=False,global_boundary_certified=False,evaluation_sealed=True)


def receipt_metadata(plan_raw,receipt_raw,known,observed):
    plan=json.loads(plan_raw);r=json.loads(receipt_raw)
    if digest(plan_raw) not in observed or r.get("plan_sha256")!=digest(plan_raw):
        raise ValueError("PLAN_REFERENCE_MISMATCH")
    for obj in (plan,r):
        if any(obj.get(k) is not v for k,v in SAFE_FLAGS.items()):raise ValueError("UNSAFE_QUARANTINE_FLAGS")
    h=r["manifest_sha256"];s=known.get(h)
    if s is None or source_session(s)!=r["session"]:raise ValueError("MANIFEST_REFERENCE_MISMATCH")
    if h in plan["prior_manifest_sha256"]:raise ValueError("PLAN_CONTAINS_CAPTURE")
    state=r["status"]
    if state=="QUARANTINED_DATA_ONLY":
        if r["temporal_status"]!="KNOWN_BOUNDARY_AND_SLOT_CHECK_PASSED" or s["kind"]!="SEALED_INTRAVELA_DEVELOPMENT":
            raise ValueError("COMPLETE_RECEIPT_MISMATCH")
        t=r["ended_at"]
        slot=plan["slot"]
        if (type(t) is not int or not slot["start"]<=t<=slot["end"] or
            not plan["prior_max_timestamp_ns"]<s["max_timestamp_ns"]<=t*NS):
            raise ValueError("RECEIPT_CLOCK_MISMATCH")
    elif state=="RECOVERED_DIAGNOSTIC_ONLY":
        if (r["capture_state"]!="INCOMPLETE" or r["temporal_status"]!="NOT_REVALIDATED" or
            r["original_code_equivalence_verified"] is not False or r["unsealed_suffix_excluded"] is not True or
            s["kind"]!="LOCAL_SEALED_PREFIX" or r["records"]!=s["records"]):
            raise ValueError("RECOVERY_RECEIPT_MISMATCH")
        t=r["recovered_at"]
        if type(t) is not int or t*NS<s["max_timestamp_ns"]:raise ValueError("RECEIPT_CLOCK_MISMATCH")
    else:raise ValueError("UNKNOWN_RECEIPT_TYPE")
    if not MIN_SEC<=t<MAX_SEC:raise ValueError("INVALID_RECEIPT_CLOCK")
    return dict(status="RECEIPT_METADATA_MATCH",receipt_status=state,receipt_sha256=digest(receipt_raw),
                plan_sha256=digest(plan_raw),manifest_sha256=h,session=r["session"],
                receipt_clock_ns=t*NS,authorizes_trades=False,authorizes_learning=False,
                global_boundary_certified=False,confirmatory_evidence=False)


def audit_package(path,known,observed):
    # First establish safe archive layout and member bytes before interpreting receipts.
    before=Path(path).stat()
    base=inspect_zip(path,known,observed)
    extras=[]
    if not base["all_members_previously_known_or_observed"]:
        with zipfile.ZipFile(path) as z:
            names=z.namelist()
            if "plan.json" in names and "receipt.json" in names:
                plan=read_member(z,z.getinfo("plan.json"),1024*1024)
                receipt=read_member(z,z.getinfo("receipt.json"),1024*1024)
                r=receipt_metadata(plan,receipt,known,observed)
                matched_manifests=[n for n in names if n.endswith("/manifest.json") and
                    digest(read_member(z,z.getinfo(n),1024*1024))==r["manifest_sha256"]]
                if len(matched_manifests)!=1 or base["known_manifest_count"]!=1:
                    raise ValueError("RECEIPT_ARCHIVE_BINDING_MISMATCH")
                # The one unknown member must be precisely this receipt and all
                # sealed segments must have matched. No arbitrary extra accepted.
                profiles=base["unknown_member_timestamp_profiles"]
                if (base["member_counts"].get("UNKNOWN_MEMBER_BYTES")==1 and
                    base["member_counts"].get("KNOWN_SEGMENT_MISMATCH",0)==0 and
                    base["missing_or_mismatched_segments"]==0 and len(profiles)==1 and
                    profiles[0]["sha256"]==r["receipt_sha256"]):
                    extras.append(r)
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for part in iter(lambda:f.read(1024*1024),b""):h.update(part)
    after=Path(path).stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError("ARCHIVE_CHANGED")
    return dict(archive=Path(path).name,archive_sha256=h.hexdigest(),**base,
                recognized_receipts=extras,visible_member_bytes_accounted=
                base["all_members_previously_known_or_observed"] or bool(extras),
                global_boundary_certified=False,authorizes_trades=False,authorizes_learning=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path);p.add_argument("clocks",type=Path)
    p.add_argument("archives",type=Path,nargs="+")
    a=p.parse_args();inv=json.loads(a.inventory.read_bytes());clocks=json.loads(a.clocks.read_bytes())
    if clocks["input_sha256"]["inventory"]!=digest(a.inventory.read_bytes()):raise ValueError("INVENTORY_HASH_MISMATCH")
    known={s["manifest_sha256"]:s for s in inv["sources"]}
    observed={x["sha256"] for x in clocks["json_review"] if x["inspection"]=="JSON_CLOCK_FIELDS_OBSERVED_ONLY"}
    print(json.dumps([audit_package(path,known,observed) for path in a.archives],indent=2))

if __name__=="__main__":main()
