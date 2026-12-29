"""Consolidate local byte-coverage evidence without closing global review.

A covered visible byte set is not a complete capture or a certified historical
inventory. Retain all original review entries and all execution vetoes.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from conciliar_restos_inventario_v1 import reconcile_rest
from reconciliar_metadatos_inventario_v1 import reconcile as reconcile_metadata
from revisar_bloqueos_captura_v1 import digest
from revisar_inventario_pendiente_v1 import triage
from revisar_formatos_legado_v1 import source_session


def consolidate(raw,block_raw,rest_raw,metadata_raw,legacy):
    inv=json.loads(raw);block=json.loads(block_raw);rest=json.loads(rest_raw)
    reconcile_rest(raw,block_raw,rest);reconcile_metadata(inv,json.loads(metadata_raw))
    expected={n:digest(v) for n,v in dict(inventory=raw,capture_diagnostic=block_raw,
                                         rest_diagnostic=rest_raw,metadata=metadata_raw).items()}
    if legacy["input_sha256"]!=expected:raise ValueError("INPUT_HASH_MISMATCH")
    for k,v in dict(status="LEGACY_DUPLICATE_AND_TIMESTAMP_DIAGNOSTIC_ONLY",
                    global_boundary_certified=False,authorizes_trades=False,authorizes_learning=False,
                    evaluation_sealed=True,resolved_count=0).items():
        if type(legacy.get(k))!=type(v) or legacy[k]!=v:raise ValueError("UNSAFE_LEGACY_REPORT")
    seg={c["path"]+"/"+s["file"]:s for c in rest["capture_review"] for s in c["segments"]}
    captures={r["path"]:r for r in block["review"]}
    sources={s["manifest_sha256"]:s for s in inv["sources"]}
    seen=set();results={};duplicate_rows=novel_rows=0
    for r in legacy["segment_review"]:
        path=r["path"]
        if path not in seg or path in seen or r["disposition"]!="REVIEW_REQUIRED":raise ValueError("SEGMENT_SET_MISMATCH")
        seen.add(path);s=seg[path];state=r["inspection"];parent=path.rsplit("/",1)[0]
        if state not in ("EXACT_KNOWN_RAW_SEGMENT","NO_EXACT_RAW_SEGMENT_MATCH","SEGMENT_STILL_UNRESOLVED"):
            raise ValueError("UNSUPPORTED_SEGMENT_STATE")
        if state!="SEGMENT_STILL_UNRESOLVED":
            if r["observed_sha256"]!=s["sha256"]:raise ValueError("SEGMENT_HASH_MISMATCH")
            matches=r["matching_segments"]
            if not isinstance(matches,list) or bool(matches)!=(state=="EXACT_KNOWN_RAW_SEGMENT"):
                raise ValueError("MATCH_SET_MISMATCH")
            unique=set()
            for match in matches:
                h=match["manifest_sha256"];name=match["file"]
                if (h not in sources or source_session(sources[h])!=parent.rsplit("/",1)[-1]
                    or not re.fullmatch(r"segment_[0-9]{6}\.jsonl(?:\.gz)?",name)
                    or (h,name) in unique):raise ValueError("SOURCE_REFERENCE_MISMATCH")
                unique.add((h,name))
        if state=="EXACT_KNOWN_RAW_SEGMENT":
            duplicate_rows+=s["observed_rows"]
        else:novel_rows+=s["observed_rows"]
        results[path]=r
    if seen!=set(seg) or legacy["segment_counts"]!=dict(Counter(r["inspection"] for r in results.values())):
        raise ValueError("SEGMENT_SUMMARY_MISMATCH")
    expected_legacy={r["path"] for r in rest["other_review"] if r["inspection"]=="FORMAT_REQUIRES_SEMANTIC_REVIEW"}
    other={r["path"]:r for r in legacy["legacy_review"]}
    if (len(other)!=len(legacy["legacy_review"]) or set(other)!=expected_legacy or
        legacy["legacy_counts"]!=dict(Counter(r["inspection"] for r in other.values()))):
        raise ValueError("LEGACY_SET_MISMATCH")
    for p,r in other.items():
        if r["disposition"]!="REVIEW_REQUIRED":raise ValueError("UNSAFE_DISPOSITION")
        if p in results and r!=results[p]:raise ValueError("DUPLICATE_REPORT_MISMATCH")
    groups={}
    for p,r in captures.items():
        state=r["inspection"]
        if state in ("SEALED_PREFIX_REVERIFIED","EMPTY_SEALED_PREFIX_VERIFIED"):
            extra=r["unsealed_segment_file_count"]
            subset=[x for n,x in results.items() if n.rsplit("/",1)[0]==p]
            if r["unknown_file_count"]==0 and extra==0:
                group="VISIBLE_PREFIX_ACCOUNTED_NO_EXTRA"
            elif r["unknown_file_count"]==0 and len(subset)==extra and extra>0 and all(x["inspection"]=="EXACT_KNOWN_RAW_SEGMENT" for x in subset):
                group="VISIBLE_PREFIX_AND_DUPLICATE_EXTRA_ACCOUNTED"
            else:group="UNSEALED_OR_UNKNOWN_BYTES_REVIEW"
        elif state=="MANIFEST_ABSENT":
            subset=[(n,x) for n,x in results.items() if n.rsplit("/",1)[0]==p]
            group="ORPHAN_REVIEW"
            # Only describe the visible segment bytes, not archive metadata or capture completeness.
            if len(subset)==r["unverified_segment_files"]==1:
                n,x=subset[0];s=seg[n]
                if x["inspection"]=="EXACT_KNOWN_RAW_SEGMENT" and s["unresolved_rows"]==0 and any(
                    sources[m["manifest_sha256"]]["records"]==s["observed_rows"] and
                    sources[m["manifest_sha256"]]["max_timestamp_ns"]==s["observed_max_timestamp_ns"]
                    for m in x["matching_segments"]):
                    group="ORPHAN_VISIBLE_RAW_COPY_ACCOUNTED"
        else:group="TIMESTAMP_OR_CAPTURE_REVIEW"
        groups[p]=group
    rows=[]
    for x in triage(inv)["review"]:
        path=x["path"]
        group=groups.get(path)
        if group is None:
            if path in results and results[path]["inspection"]=="EXACT_KNOWN_RAW_SEGMENT":
                group="VISIBLE_RAW_DUPLICATE_ACCOUNTED"
            else:group="OTHER_ARTIFACT_REVIEW"
        rows.append(dict(path=path,reason=x["reason"],byte_coverage_group=group,disposition="REVIEW_REQUIRED"))
    return dict(status="LOCAL_BYTE_COVERAGE_LEDGER_ONLY",global_boundary_certified=False,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,resolved_count=0,
                review_count=len(rows),duplicate_observed_rows=duplicate_rows,
                observed_rows_without_exact_match_or_unresolved=novel_rows,
                capture_groups=dict(Counter(groups.values())),
                visible_capture_raw_bytes_accounted=sum(v in ("VISIBLE_PREFIX_ACCOUNTED_NO_EXTRA","VISIBLE_PREFIX_AND_DUPLICATE_EXTRA_ACCOUNTED","ORPHAN_VISIBLE_RAW_COPY_ACCOUNTED") for v in groups.values()),
                review=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("inventory","capture_diagnostic","rest_diagnostic","metadata","legacy"):p.add_argument(n,type=Path)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    r=consolidate(a.inventory.read_bytes(),a.capture_diagnostic.read_bytes(),a.rest_diagnostic.read_bytes(),a.metadata.read_bytes(),json.loads(a.legacy.read_bytes()))
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2)
    print(json.dumps({k:v for k,v in r.items() if k!="review"},indent=2))

if __name__=="__main__":main()
