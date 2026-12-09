"""Offline verification of development session evidence. No capture entrypoint."""
import json
from math import isfinite
from pathlib import Path
from almacenar_intravela_v2 import verify, open_segment, file_digest
from plan_captura_desarrollo_v2 import Plan

def inspect_session(path, plan, index):
    path = Path(path)
    if not isinstance(plan, Plan):
        raise TypeError("INVALID_PLAN")
    plan.bounds(index)
    if path.is_symlink() or any(p.is_symlink() for p in path.iterdir()):
        raise ValueError("SYMLINK_SESSION")
    manifest = path / "manifest.json"
    digest = file_digest(manifest)
    m = verify(path)
    if m.get("compression") != "gzip" or m.get("compression_level") != 6:
        raise ValueError("INVALID_COMPRESSION_POLICY")
    report_path = path.parent / (path.name + "_audit.json")
    if report_path.is_symlink():
        raise ValueError("SYMLINK_AUDIT")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if (report.get("status") != "PILOT_ACCEPTED"
            or report.get("session") != path.name
            or report.get("manifest_sha256") != digest
            or report.get("records") != m["records"]
            or report.get("authorizes_trades") is not False
            or report.get("authorizes_learning") is not False
            or report.get("evaluation_sealed") is not True):
        raise ValueError("AUDIT_MISMATCH")
    initial, final = report.get("balance_initial"), report.get("balance_final")
    if (any(type(v) not in (int, float) or not isfinite(v) or v < 0
            for v in (initial, final)) or initial != final):
        raise ValueError("BALANCE_UNVERIFIED")
    q = report["queue"]
    if (any(type(q[k]) is not int or q[k] < 0 for k in ("accepted", "ignored", "written"))
            or q["written"] != m["records"]
            or q["accepted"] != q["ignored"] + q["written"]):
        raise ValueError("QUEUE_MISMATCH")
    first = last = None
    count = 0
    for s in m["segments"]:
        with open_segment(path / s["file"], "rt") as f:
            for line in f:
                row = json.loads(line)
                t = row["receive_ns"]
                if not plan.receipt_in_block(index, t):
                    raise ValueError("RECEIPT_OUTSIDE_BLOCK")
                first = t if first is None else min(first, t)
                last = t if last is None else max(last, t)
                count += 1
    if count != m["records"] or file_digest(manifest) != digest:
        raise ValueError("SESSION_CHANGED")
    stored = sum(p.stat().st_size for p in path.iterdir()) + report_path.stat().st_size
    if stored > plan.max_session_bytes:
        raise ValueError("SESSION_BUDGET_EXCEEDED")
    return dict(session=path.name, first_receive_ns=first, last_receive_ns=last,
                records=count, manifest_sha256=digest,
                audit_sha256=file_digest(report_path), stored_bytes=stored)

def aggregate(evidence, plan):
    """Summarize verified sessions, not a certificate of continuous coverage."""
    seen = set()
    digests = set()
    blocks = set()
    stored = records = 0
    for index, e in evidence:
        if index in blocks or e["session"] in seen or e["manifest_sha256"] in digests:
            raise ValueError("DUPLICATE_EVIDENCE")
        if (not plan.receipt_in_block(index, e["first_receive_ns"])
                or not plan.receipt_in_block(index, e["last_receive_ns"])
                or e["first_receive_ns"] > e["last_receive_ns"]
                or any(type(e[k]) is not int or e[k] <= 0 for k in ("stored_bytes", "records"))):
            raise ValueError("INVALID_EVIDENCE")
        blocks.add(index)
        seen.add(e["session"])
        digests.add(e["manifest_sha256"])
        stored += e["stored_bytes"]
        records += e["records"]
    if stored > plan.max_total_bytes:
        raise ValueError("TOTAL_DISK_BUDGET")
    return dict(status="DEVELOPMENT_ONLY", verified_blocks=len(blocks),
                planned_blocks=plan.count, records=records, verified_bytes=stored,
                coverage_certified=False, authorizes_trades=False,
                authorizes_learning=False, evaluation_sealed=True)
