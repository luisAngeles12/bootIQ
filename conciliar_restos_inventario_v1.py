"""Strict reconciliation of reported observations; no promotion or certification."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from conciliar_bloqueos_captura_v1 import reconcile
from revisar_inventario_pendiente_v1 import triage,SHA,PILOT
from revisar_bloqueos_captura_v1 import SEGMENT
from inventariar_fuentes_reversion_v1 import MIN_SEC,MAX_SEC,NS


def check_count(n):
    if type(n) is not int or n<0:raise ValueError("INVALID_COUNT")
    return n


def check_digest(s):
    if not isinstance(s,str) or not SHA.fullmatch(s):raise ValueError("INVALID_HASH")
    return s


def reconcile_rest(raw,block_raw,report):
    inv=json.loads(raw);block=json.loads(block_raw)
    reconcile(raw,block)
    if report["input_sha256"]!={"inventory":hashlib.sha256(raw).hexdigest(),
                                "diagnostic":hashlib.sha256(block_raw).hexdigest()}:
        raise ValueError("INPUT_HASH_MISMATCH")
    for k,v in {"status":"REMAINING_ARTIFACT_DIAGNOSTIC_ONLY","global_boundary_certified":False,
                "authorizes_trades":False,"authorizes_learning":False,
                "evaluation_sealed":True,"resolved_count":0}.items():
        if type(report.get(k))!=type(v) or report[k]!=v:raise ValueError("UNSAFE_REPORT")
    expected={x["path"]:x for x in block["review"] if x.get("unsealed_segment_file_count",x.get("unverified_segment_files",0))}
    seen=set();segments=[];max_seen=inv["max_timestamp_ns"];good=bad=0
    for r in report["capture_review"]:
        path=r["path"]
        if path not in expected or path in seen:raise ValueError("CAPTURE_SET_MISMATCH")
        seen.add(path);old=expected[path]
        if r["inspection"]!="EXTRA_SEGMENTS_PROFILED":raise ValueError("CAPTURE_UNRESOLVED")
        if len(r["segments"])!=old.get("unsealed_segment_file_count",old.get("unverified_segment_files",0)):
            raise ValueError("SEGMENT_COUNT_MISMATCH")
        names=set()
        for x in r["segments"]:
            if not SEGMENT.fullmatch(x["file"]) or x["file"] in names:raise ValueError("INVALID_SEGMENT_NAME")
            names.add(x["file"])
            if x["inspection"]!="UNSEALED_TIMESTAMP_OBSERVATION_ONLY" or x["certified"] is not False:
                raise ValueError("UNSAFE_SEGMENT")
            check_digest(x["sha256"]);n=check_count(x["observed_rows"]);b=check_count(x["unresolved_rows"])
            t=x["observed_max_timestamp_ns"]
            if (n==0 and t is not None) or (n>0 and (type(t) is not int or not MIN_SEC*NS<=t<MAX_SEC*NS)):
                raise ValueError("INVALID_TIMESTAMP_BOUND")
            good+=n;bad+=b
            if t is not None:max_seen=max(max_seen,t)
            segments.append(x)
    if seen!=set(expected) or report["capture_count"]!=len(seen) or report["segment_counts"]!=dict(Counter(x["inspection"] for x in segments)):
        raise ValueError("CAPTURE_SUMMARY_MISMATCH")
    expected={x["path"] for x in triage(inv)["review"] if x["category"]=="OTHER"}
    seen=set();hashes={s["manifest_sha256"] for s in inv["sources"]};sessions=set()
    for s in inv["sources"]:
        for p in [s["source"],*s.get("local_copies",[])]:sessions.update(PILOT.findall(p))
        if s.get("session"):sessions.add(s["session"])
    matched=Counter()
    for r in report["other_review"]:
        if r["path"] not in expected or r["path"] in seen or r["disposition"]!="REVIEW_REQUIRED":
            raise ValueError("OTHER_RECORD_MISMATCH")
        seen.add(r["path"])
        if r["inspection"]=="JSON_PARSED_UNVERIFIED":
            check_digest(r["sha256"])
            hs=r["matching_manifest_refs"];ss=r["matching_session_refs"]
            if (not isinstance(hs,list) or not isinstance(ss,list) or len(set(hs))!=len(hs) or len(set(ss))!=len(ss)
                    or not set(hs)<=hashes or not set(ss)<=sessions):raise ValueError("UNKNOWN_REFERENCE")
            matched["both" if hs and ss else "hash_only" if hs else "session_only" if ss else "neither"]+=1
        elif r["inspection"]!="FORMAT_REQUIRES_SEMANTIC_REVIEW" or any(k in r for k in ("sha256","matching_manifest_refs","matching_session_refs")):
            raise ValueError("OTHER_INSPECTION_INVALID")
    if seen!=expected or report["other_counts"]!=dict(Counter(r["inspection"] for r in report["other_review"])):
        raise ValueError("OTHER_SUMMARY_MISMATCH")
    return dict(status="OBSERVATIONS_RECONCILED_ONLY",global_boundary_certified=False,authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,resolved_count=0,
                observed_rows=good,unresolved_rows=bad,observed_segments=len(segments),
                max_observed_segment_ns=max((x["observed_max_timestamp_ns"] for x in segments if x["observed_max_timestamp_ns"] is not None),default=None),
                inventory_max_timestamp_ns=inv["max_timestamp_ns"],combined_observed_max_timestamp_ns=max_seen,
                json_reference_groups=dict(matched))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("inventory","capture_diagnostic","rest_diagnostic"):p.add_argument(n,type=Path)
    a=p.parse_args();print(json.dumps(reconcile_rest(a.inventory.read_bytes(),a.capture_diagnostic.read_bytes(),json.loads(a.rest_diagnostic.read_bytes())),indent=2))

if __name__=="__main__":main()
