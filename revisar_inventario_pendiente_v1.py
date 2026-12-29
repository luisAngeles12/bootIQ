"""Read-only triage of existing research inventory. Never certifies independence.

The optional --root inspects explicitly listed pending JSON files only.
Exports hashes and counts, not report contents, market data or credentials.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat

PILOT = re.compile(r"pilot_[a-f0-9]{32}")
SUPERVISOR = re.compile(r"supervisor_[a-f0-9]{32}")
SHA = re.compile(r"[a-f0-9]{64}")
MAX_JSON = 8 * 1024 * 1024


def safe_relative(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ValueError("UNSAFE_PATH")
    p = PurePosixPath(value)
    if p.is_absolute() or any(x in ("", ".", "..") for x in value.split("/")):
        raise ValueError("UNSAFE_PATH")
    return p


def category(path, reason):
    if reason != "UNPARSED_RESEARCH_ARTIFACT":
        return "CAPTURE_OR_TIMESTAMP_BLOCKER"
    name = path.name
    if PILOT.fullmatch(name.removesuffix("_audit.json")):
        return "AUDIT_FILENAME"
    if PILOT.fullmatch(name.removesuffix("_failure.json")):
        return "FAILURE_FILENAME"
    if name == "supervisor.json":
        return "SUPERVISOR_FILENAME"
    if name == "progress.json":
        return "PROGRESS_FILENAME"
    return "OTHER"


def safe_file(root, relative):
    path = root
    for part in relative.parts:
        path = path / part
        s = path.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 1024:
            raise ValueError("LINK_NOT_ALLOWED")
    if not path.is_file() or path.stat().st_size > MAX_JSON:
        raise ValueError("NOT_SMALL_REGULAR_FILE")
    return path


def inspect_json(root, relative, sessions, hashes):
    try:
        p = safe_file(root, relative)
        with p.open("rb") as f:
            raw = f.read(MAX_JSON + 1)
        if len(raw) > MAX_JSON:
            raise ValueError("SIZE_LIMIT")
        def strict_pairs(pairs):
            result = {}
            for k, v in pairs:
                if k in result:
                    raise ValueError("DUPLICATE_KEY")
                result[k] = v
            return result
        def reject_constant(_):
            raise ValueError("NONFINITE_JSON")
        obj = json.loads(raw, object_pairs_hook=strict_pairs, parse_constant=reject_constant)
        if not isinstance(obj, (dict, list)):
            raise ValueError("NOT_JSON_COLLECTION")
        pending = [obj]
        found_sessions, found_hashes = set(), set()
        while pending:
            value = pending.pop()
            if isinstance(value, dict):
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
            elif isinstance(value, str):
                if value in sessions:
                    found_sessions.add(value)
                if value in hashes:
                    found_hashes.add(value)
        return {"inspection": "JSON_PARSED_UNVERIFIED",
                "sha256": hashlib.sha256(raw).hexdigest(),
                "matching_session_refs": sorted(found_sessions),
                "matching_manifest_refs": sorted(found_hashes)}
    except (OSError, ValueError, RecursionError, UnicodeError, OverflowError):
        return {"inspection": "UNRESOLVED_JSON"}


def triage(data, root=None):
    if (data.get("global_boundary_certified") is not False or
        data.get("authorizes_trades") is not False or
        data.get("authorizes_learning") is not False or
        data.get("evaluation_sealed") is not True):
        raise ValueError("UNSAFE_INVENTORY")
    sources = data["sources"]
    review = data["review"]
    if not sources or len(review) != data["needs_review_count"]:
        raise ValueError("INCONSISTENT_COUNTS")
    hashes = set()
    sessions = defaultdict(set)
    supervisors = defaultdict(set)
    for s in sources:
        h = s["manifest_sha256"]
        if not isinstance(h, str) or not SHA.fullmatch(h) or h in hashes:
            raise ValueError("INVALID_OR_DUPLICATE_HASH")
        hashes.add(h)
        for raw in [s["source"], *s.get("local_copies", [])]:
            path = safe_relative(raw)
            ids = {p for p in path.parts if PILOT.fullmatch(p)}
            session = s.get("session")
            if session is not None:
                if not isinstance(session, str) or not PILOT.fullmatch(session):
                    raise ValueError("INVALID_SESSION")
                ids.add(session)
            for sid in ids:
                sessions[sid].add(h)
            for part in path.parts:
                if SUPERVISOR.fullmatch(part):
                    supervisors[part].update(ids)
        if type(s["max_timestamp_ns"]) is not int or s["max_timestamp_ns"] <= 0:
            raise ValueError("INVALID_BOUNDARY")
    if max(s["max_timestamp_ns"] for s in sources) != data["max_timestamp_ns"]:
        raise ValueError("BOUNDARY_MISMATCH")
    rows = []
    seen = set()
    root = Path(root).resolve(strict=True) if root is not None else None
    if root is not None and not root.is_dir():
        raise ValueError("ROOT_NOT_DIRECTORY")
    for issue in review:
        path = safe_relative(issue["path"])
        reason = issue["reason"]
        key = (str(path), reason)
        if key in seen:
            raise ValueError("DUPLICATE_REVIEW")
        seen.add(key)
        group = category(path, reason)
        # Filename/path matches are routing hints only. They close no issues.
        hinted = set()
        for part in path.parts:
            hinted.update(PILOT.findall(part))
            if part in supervisors:
                hinted.update(supervisors[part])
        matches = sorted(hinted.intersection(sessions))
        row = {"path": str(path), "reason": reason, "category": group,
               "path_session_hints": matches, "disposition": "REVIEW_REQUIRED"}
        if root is not None and reason == "UNPARSED_RESEARCH_ARTIFACT" and group in {
            "AUDIT_FILENAME", "FAILURE_FILENAME", "SUPERVISOR_FILENAME", "PROGRESS_FILENAME"
        }:
            row.update(inspect_json(root, path, sessions, hashes))
        rows.append(row)
    return {"status": "TRIAGE_ONLY", "global_boundary_certified": False,
            "authorizes_trades": False, "authorizes_learning": False,
            "evaluation_sealed": True, "sources": len(sources),
            "known_session_ids": len(sessions),
            "review_count": len(rows), "resolved_count": 0,
            "categories": dict(Counter(r["category"] for r in rows)),
            "path_hint_count": sum(bool(r["path_session_hints"]) for r in rows),
            "inspections": dict(Counter(r.get("inspection", "NOT_INSPECTED") for r in rows)),
            "max_timestamp_ns": data["max_timestamp_ns"],
            "review": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory", type=Path)
    p.add_argument("--root", type=Path, help="Optional local BootIQ root; read-only")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    data = json.loads(args.inventory.read_bytes())
    report = triage(data, args.root)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, allow_nan=False)
    print(json.dumps({k:v for k,v in report.items() if k != "review"}, indent=2))


if __name__ == "__main__":
    main()
