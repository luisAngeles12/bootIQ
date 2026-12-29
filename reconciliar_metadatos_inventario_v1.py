"""Offline reconciliation of inventory and triage report; no broker or labels.

Matches prove consistency of reported references, not the contents or origin
of original files. None of the review items are closed by this tool.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from revisar_inventario_pendiente_v1 import triage, PILOT, SHA


def reconcile(inventory, metadata):
    baseline = triage(inventory)
    for key in ("status", "global_boundary_certified", "authorizes_trades",
                "authorizes_learning", "evaluation_sealed", "sources",
                "known_session_ids", "review_count", "resolved_count",
                "categories", "path_hint_count", "max_timestamp_ns"):
        if metadata.get(key) != baseline[key]:
            raise ValueError("METADATA_BASELINE_MISMATCH:" + key)
    known = {}
    for source in inventory["sources"]:
        refs = set()
        for path in [source["source"], *source.get("local_copies", [])]:
            refs.update(PILOT.findall(path))
        if source.get("session"):
            refs.add(source["session"])
        known[source["manifest_sha256"]] = refs
    all_sessions = set().union(*known.values())
    originals = {(r["path"], r["reason"]):r for r in baseline["review"]}
    seen, seen_digests = set(), set()
    matches, sessions = set(), set()
    rows = []
    for r in metadata["review"]:
        key = (r["path"], r["reason"])
        if key not in originals or key in seen:
            raise ValueError("UNKNOWN_OR_DUPLICATE_REVIEW")
        seen.add(key)
        base = originals[key]
        for field in ("category", "path_session_hints", "disposition"):
            if r.get(field) != base[field]:
                raise ValueError("REVIEW_BASELINE_MISMATCH:"+field)
        state = r.get("inspection", "NOT_INSPECTED")
        refs = r.get("matching_session_refs", [])
        hashes = r.get("matching_manifest_refs", [])
        if (not isinstance(refs, list) or not isinstance(hashes, list)
                or any(not isinstance(x, str) for x in refs+hashes)
                or len(set(refs)) != len(refs) or len(set(hashes)) != len(hashes)
                or not set(refs)<=all_sessions or not set(hashes)<=set(known)):
            raise ValueError("INVALID_REFERENCE")
        if state == "JSON_PARSED_UNVERIFIED":
            digest = r.get("sha256")
            if not isinstance(digest, str) or not SHA.fullmatch(digest):
                raise ValueError("INVALID_REPORT_DIGEST")
            seen_digests.add(digest)
            linked = set().union(*(known[h] for h in hashes)) if hashes else set()
            if hashes and set(refs) == linked and linked and all(known[h] for h in hashes):
                hints = set(base["path_session_hints"])
                if hints and not set(refs)<=hints:
                    category = "PATH_REFERENCE_CONFLICT"
                else:
                    category = "CONSISTENT_REPORTED_REFERENCES"
                    matches.update(hashes)
                    sessions.update(refs)
            elif hashes:
                category = "MANIFEST_SESSION_CONFLICT"
            elif refs:
                category = "SESSION_ONLY"
            else:
                category = "NO_KNOWN_INTERNAL_REFERENCE"
        elif state in ("NOT_INSPECTED", "UNRESOLVED_JSON"):
            if hashes or refs or "sha256" in r:
                raise ValueError("UNEXPECTED_UNINSPECTED_EVIDENCE")
            category = state
        else:
            raise ValueError("UNKNOWN_INSPECTION_STATE")
        rows.append({"path":r["path"],"reason":r["reason"],"category":category,
                     "inspection":state,"disposition":"REVIEW_REQUIRED"})
    if seen != set(originals):
        raise ValueError("MISSING_REVIEW_ROWS")
    inspection_counts = dict(Counter(r["inspection"] for r in rows))
    if metadata["inspections"] != inspection_counts:
        raise ValueError("INSPECTION_COUNT_MISMATCH")
    return {"status":"REFERENCE_RECONCILIATION_ONLY", "global_boundary_certified":False,
            "authorizes_trades":False,"authorizes_learning":False,"evaluation_sealed":True,
            "review_count":len(rows),"resolved_count":0,
            "unique_report_digests":len(seen_digests),"consistent_manifest_refs":len(matches),
            "consistent_session_refs":len(sessions),
            "counts":dict(Counter(r["category"] for r in rows)),
            "review":rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory", type=Path)
    p.add_argument("metadata", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    raw_i, raw_m = a.inventory.read_bytes(), a.metadata.read_bytes()
    result = reconcile(json.loads(raw_i), json.loads(raw_m))
    result["input_sha256"] = {"inventory":hashlib.sha256(raw_i).hexdigest(),
                              "metadata":hashlib.sha256(raw_m).hexdigest()}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!="review"},indent=2))


if __name__ == "__main__":
    main()
