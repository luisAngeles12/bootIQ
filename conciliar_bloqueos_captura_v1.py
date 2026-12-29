"""Bind the local capture diagnostic to its exact inventory; never certify data."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from revisar_bloqueos_captura_v1 import audit
from revisar_inventario_pendiente_v1 import SHA


def integer(value):
    if type(value) is not int or value < 0:
        raise ValueError("INVALID_COUNT")
    return value


def digest(value):
    if not isinstance(value,str) or not SHA.fullmatch(value):
        raise ValueError("INVALID_DIGEST")


def reconcile(raw, report):
    baseline = audit(json.loads(raw))
    if report.get("inventory_sha256") != hashlib.sha256(raw).hexdigest():
        raise ValueError("INVENTORY_DIGEST_MISMATCH")
    for key in ("status","global_boundary_certified","authorizes_trades",
                "authorizes_learning","evaluation_sealed","target_count",
                "resolved_count","known_prefix_records"):
        if type(report.get(key)) != type(baseline[key]) or report[key] != baseline[key]:
            raise ValueError("BASELINE_MISMATCH:"+key)
    expected={(r["path"],r["reason"]):r for r in baseline["review"]}
    seen=set(); rows=[]; records=0; tail_files=tail_bytes=0
    for r in report["review"]:
        key=(r["path"],r["reason"])
        if key not in expected or key in seen:
            raise ValueError("UNKNOWN_OR_DUPLICATE_ROW")
        seen.add(key)
        base=expected[key]
        if any(type(r.get(k))!=type(v) or r[k]!=v for k,v in base.items()):
            raise ValueError("ROW_BASELINE_MISMATCH")
        state=r["inspection"]
        if state in {"SEALED_PREFIX_REVERIFIED","EMPTY_SEALED_PREFIX_VERIFIED"}:
            digest(r["manifest_sha256"])
            count=integer(r["verified_records"])
            segments=integer(r["sealed_segment_count"])
            tails=integer(r["unsealed_segment_file_count"])
            size=integer(r["unsealed_segment_bytes"])
            other=integer(r["unknown_file_count"])
            if (tails==0 and size!=0) or segments>count:
                raise ValueError("INCONSISTENT_SEGMENTS")
            if state=="SEALED_PREFIX_REVERIFIED":
                if count<=0 or segments<=0 or count!=base["known_records"] or r["manifest_sha256"]!=base["known_manifest_sha256"]:
                    raise ValueError("PREFIX_MISMATCH")
                group="KNOWN_PREFIX_WITH_EXTRA_FILES" if tails or other else "KNOWN_PREFIX_NO_EXTRA_FILES"
            else:
                if count or segments or base["known_records"] or base["known_manifest_sha256"] is not None:
                    raise ValueError("EMPTY_PREFIX_MISMATCH")
                group="EMPTY_PREFIX_WITH_EXTRA_FILES" if tails or other else "EMPTY_PREFIX_NO_EXTRA_FILES"
            records+=count; tail_files+=tails; tail_bytes+=size
        elif state=="MANIFEST_ABSENT":
            integer(r["unverified_segment_files"]);integer(r["unknown_file_count"])
            if base["reason"]!="MISSING_PILOT_MANIFEST":
                raise ValueError("UNEXPECTED_ABSENT_MANIFEST")
            group="ORPHAN_CAPTURE"
        elif state=="HISTORY_TIMESTAMP_PROFILE_ONLY":
            if base["path"]!="historial_bot.csv":
                raise ValueError("UNEXPECTED_HISTORY_PROFILE")
            digest(r["sha256"]);integer(r["records"])
            integer(r["valid_timestamp_cells"]);ambiguous=integer(r["ambiguous_timezone_cells"])
            errors=r["errors_by_known_field"]
            if not isinstance(errors,dict) or sum(integer(v) for k,v in errors.items() if k!="OTHER_TIMESTAMP_ERROR")!=ambiguous:
                raise ValueError("INCONSISTENT_HISTORY_PROFILE")
            group="HISTORY_TIMEZONE_UNRESOLVED"
            if ambiguous==0: group="HISTORY_PROFILE_REVIEW"
        else:
            # Unknown or changed evidence is not accepted by this reconciliation.
            raise ValueError("UNSUPPORTED_INSPECTION_STATE")
        rows.append(dict(path=key[0],reason=key[1],inspection=state,group=group,disposition="REVIEW_REQUIRED"))
    if seen!=set(expected) or dict(Counter(r["inspection"] for r in rows))!=report["counts"]:
        raise ValueError("INCOMPLETE_OR_INCONSISTENT_REPORT")
    return dict(status="CAPTURE_EVIDENCE_RECONCILED_ONLY",global_boundary_certified=False,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                target_count=len(rows),resolved_count=0,verified_prefix_records_reported=records,
                extra_segment_files_reported=tail_files,extra_segment_bytes_reported=tail_bytes,
                groups=dict(Counter(r["group"] for r in rows)),review=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path);p.add_argument("diagnostic",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();raw=a.inventory.read_bytes();report=a.diagnostic.read_bytes()
    result=reconcile(raw,json.loads(report))
    result["input_sha256"]={"inventory":hashlib.sha256(raw).hexdigest(),"diagnostic":hashlib.sha256(report).hexdigest()}
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!="review"},indent=2))

if __name__=="__main__":main()
