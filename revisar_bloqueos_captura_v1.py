"""Triage of capture and timestamp blockers; read-only, no orders or learning.

Without --root, reconcile inventory metadata. With --root, verify original
sealed prefixes using the existing capture verifier and inventory only
metadata about unsealed tails. Never promote an unsealed record.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import stat
import zlib

from revisar_inventario_pendiente_v1 import triage, safe_relative, PILOT

CAPTURE_REASONS = {"INCOMPLETE_CAPTURE_UNSEALED_SUFFIX",
                   "CAPTURE_UNRESOLVED:ValueError:NO_SEALED_RECORDS",
                   "MISSING_PILOT_MANIFEST"}
TZ_REASON = "SOURCE_UNRESOLVED:ValueError:UNRESOLVED_TIMEZONE"
SEGMENT = re.compile(r"segment_[0-9]{6}\.jsonl(?:\.gz)?(?:\.part)?")
MAX_MANIFEST = 1024*1024
MAX_CAPTURE_BYTES = 1024*1024*1024
MAX_HISTORY = 32*1024*1024


def no_link(path):
    s = path.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 1024:
        raise ValueError("LINK_NOT_ALLOWED")
    return s


def locate(root, relative):
    p = root
    for part in safe_relative(relative).parts:
        p = p/part
        no_link(p)
    return p


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def snapshot(path):
    """Directory of known capture files only: no contents of unsealed files."""
    entries = {}
    for p in path.iterdir():
        if len(entries) >= 1025:
            raise ValueError("TOO_MANY_ENTRIES")
        s = no_link(p)
        if not stat.S_ISREG(s.st_mode):
            raise ValueError("NOT_REGULAR_CAPTURE_FILE")
        entries[p.name] = (s.st_size, s.st_mtime_ns)
    return entries


def inspect_capture(root, row, *, verifier=None, empty_verifier=None):
    try:
        p = locate(root,row["path"])
        if not p.is_dir() or not PILOT.fullmatch(p.name):
            raise ValueError("NOT_PILOT_DIRECTORY")
        before = snapshot(p)
        if "manifest.json" not in before:
            return {"inspection":"MANIFEST_ABSENT",
                    "unverified_segment_files":sum(bool(SEGMENT.fullmatch(n)) for n in before),
                    "unknown_file_count":sum(not SEGMENT.fullmatch(n) for n in before)}
        if before["manifest.json"][0] > MAX_MANIFEST:
            raise ValueError("MANIFEST_TOO_LARGE")
        raw = (p/"manifest.json").read_bytes()
        if len(raw) > MAX_MANIFEST:
            raise ValueError("MANIFEST_TOO_LARGE")
        manifest = json.loads(raw)
        if not isinstance(manifest,dict) or manifest.get("session") != p.name:
            raise ValueError("MANIFEST_SESSION_MISMATCH")
        segments = manifest["segments"]
        if not isinstance(segments,list) or len(segments)>1024:
            raise ValueError("SEGMENT_LIMIT")
        names = [s["file"] for s in segments]
        if (len(set(names))!=len(names) or any(not isinstance(n,str) or
                not re.fullmatch(r"segment_[0-9]{6}\.jsonl(?:\.gz)?",n) or
                n not in before for n in names)):
            raise ValueError("INVALID_SEGMENT_NAMES")
        if (any(type(s["bytes"]) is not int or not 0<s["bytes"]<=32*1024*1024
                for s in segments) or sum(s["bytes"] for s in segments)>MAX_CAPTURE_BYTES or
                sum(before[n][0] for n in names)>MAX_CAPTURE_BYTES or
                type(manifest["max_bytes"]) is not int or not 0<manifest["max_bytes"]<=32*1024*1024 or
                type(manifest["annotation"]["capacity"]) is not int or
                not 0<manifest["annotation"]["capacity"]<=200000):
            raise ValueError("CAPTURE_BUDGET_EXCEEDED")
        extra = set(before)-set(names)-{"manifest.json"}
        tails = [n for n in extra if SEGMENT.fullmatch(n)]
        if not segments and manifest.get("records")==0:
            if empty_verifier is None:
                from almacenar_intravela_v2 import verify_sealed_prefix
                empty_verifier = verify_sealed_prefix
            if empty_verifier(p)!=manifest:
                raise ValueError("MANIFEST_CHANGED")
            status = "EMPTY_SEALED_PREFIX_VERIFIED"
            count = 0
        else:
            if verifier is None:
                from inventariar_fuentes_reversion_v1 import capture_source
                verifier = capture_source
            source, incomplete = verifier(p)
            if source["manifest_sha256"]!=digest(raw):
                raise ValueError("MANIFEST_CHANGED")
            count = source["records"]
            status = "SEALED_PREFIX_REVERIFIED" if incomplete else "COMPLETE_CAPTURE_REVERIFIED"
            if row["known_manifest_sha256"] is not None and (
                    row["known_manifest_sha256"]!=source["manifest_sha256"] or
                    row["known_records"]!=count or
                    row["known_max_timestamp_ns"]!=source["max_timestamp_ns"]):
                status = "KNOWN_PREFIX_METADATA_CHANGED"
        if snapshot(p)!=before or (p/"manifest.json").read_bytes()!=raw:
            raise ValueError("CAPTURE_CHANGED")
        return {"inspection":status,"manifest_sha256":digest(raw),
                "verified_records":count,"sealed_segment_count":len(names),
                "unsealed_segment_file_count":len(tails),
                "unsealed_segment_bytes":sum(before[n][0] for n in tails),
                "unknown_file_count":len(extra)-len(tails)}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,ImportError,
            OverflowError,RuntimeError,RecursionError,EOFError,zlib.error):
        return {"inspection":"CAPTURE_STILL_UNRESOLVED"}


def inspect_history(root, *, timestamp_parser=None, time_fields=None):
    try:
        if timestamp_parser is None:
            from inventariar_fuentes_reversion_v1 import timestamp_ns, TIME_FIELDS
            timestamp_parser, time_fields = timestamp_ns, TIME_FIELDS
        p = locate(root,"historial_bot.csv")
        before = p.stat()
        if not p.is_file() or before.st_size>MAX_HISTORY:
            raise ValueError("HISTORY_BUDGET")
        with p.open("rb") as f:
            raw = f.read(MAX_HISTORY+1)
        if len(raw)>MAX_HISTORY:
            raise ValueError("HISTORY_BUDGET")
        import io
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""))
        if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames):
            raise ValueError("INVALID_HEADER")
        fields = [f for f in time_fields if f in reader.fieldnames]
        if not fields:
            raise ValueError("NO_TIMESTAMP_FIELDS")
        errors = Counter()
        count = valid = ambiguous = 0
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError("MALFORMED_ROW")
            count+=1
            for field in fields:
                value = row.get(field)
                if not value:
                    continue
                try:
                    timestamp_parser(value,field)
                    valid+=1
                except ValueError as exc:
                    if exc.args==("UNRESOLVED_TIMEZONE",):
                        ambiguous+=1
                        errors[field]+=1
                    else:
                        errors["OTHER_TIMESTAMP_ERROR"]+=1
        after = p.stat()
        with p.open("rb") as f:
            check = f.read(MAX_HISTORY+1)
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns) or check!=raw:
            raise ValueError("HISTORY_CHANGED")
        return {"inspection":"HISTORY_TIMESTAMP_PROFILE_ONLY","sha256":digest(raw),
                "records":count,"valid_timestamp_cells":valid,
                "ambiguous_timezone_cells":ambiguous,"errors_by_known_field":dict(errors)}
    except (OSError,ValueError,TypeError,KeyError,ImportError,UnicodeError,csv.Error,OverflowError):
        return {"inspection":"HISTORY_STILL_UNRESOLVED"}


def audit(inventory, root=None):
    baseline = triage(inventory)
    source_by_path = {}
    for s in inventory["sources"]:
        for raw in [s["source"],*s.get("local_copies",[])]:
            source_by_path.setdefault(raw,[]).append(s)
    root = Path(root).resolve(strict=True) if root is not None else None
    if root is not None and not root.is_dir():
        raise ValueError("ROOT_NOT_DIRECTORY")
    result = []
    for row in baseline["review"]:
        reason = row["reason"]
        if reason in CAPTURE_REASONS:
            matches = source_by_path.get(row["path"],[])
            if len(matches)>1:
                raise ValueError("AMBIGUOUS_SOURCE_PATH")
            match = matches[0] if matches else {}
            item = {"path":row["path"],"reason":reason,
                    "known_manifest_sha256":match.get("manifest_sha256"),
                    "known_records":match.get("records",0),
                    "known_max_timestamp_ns":match.get("max_timestamp_ns"),
                    "disposition":"REVIEW_REQUIRED"}
            if root is not None:
                item.update(inspect_capture(root,item))
            result.append(item)
        elif reason==TZ_REASON and row["path"]=="historial_bot.csv":
            item = {"path":row["path"],"reason":reason,"disposition":"REVIEW_REQUIRED"}
            if root is not None:
                item.update(inspect_history(root))
            result.append(item)
    return {"status":"CAPTURE_BLOCKER_DIAGNOSTIC_ONLY","global_boundary_certified":False,
            "authorizes_trades":False,"authorizes_learning":False,"evaluation_sealed":True,
            "target_count":len(result),"resolved_count":0,
            "known_prefix_records":sum(x.get("known_records",0) for x in result),
            "counts":dict(Counter(x.get("inspection","NOT_INSPECTED") for x in result)),
            "review":result}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path)
    p.add_argument("--root",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    raw=a.inventory.read_bytes()
    report=audit(json.loads(raw),a.root)
    report["inventory_sha256"]=digest(raw)
    with a.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in report.items() if k!="review"},indent=2))


if __name__=="__main__":
    main()
