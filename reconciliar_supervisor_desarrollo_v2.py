"""Read-only inspection of existing supervisor output. Never starts capture."""
import json
import hashlib
import re
from pathlib import Path
from almacenar_intravela_v2 import file_digest
from politica_reintentos_desarrollo_v2 import next_decision
from manifiesto_captura_desarrollo_v2 import inspect_session
from supervisor_intravela_v2 import classify
from recursos_captura_desarrollo_v2 import inventory

def reconcile_supervisor(root, plan, index, now_ns):
    root = Path(root)
    plan.bounds(index)
    resources = inventory(root)
    if resources["stored_bytes"] > plan.max_total_bytes:
        raise ValueError("TOTAL_DISK_BUDGET")
    if not re.fullmatch(r"supervisor_[0-9a-f]{32}", root.name):
        raise ValueError("INVALID_SUPERVISOR_ID")
    report_path = root/"supervisor.json"
    report_bytes = report_path.read_bytes()
    report_digest = hashlib.sha256(report_bytes).hexdigest()
    report = json.loads(report_bytes.decode("utf-8"))
    if (report.get("status") != "ACCEPTED"
            or report.get("authorizes_trades") is not False
            or report.get("authorizes_learning") is not False
            or report.get("evaluation_sealed") is not True):
        raise ValueError("SUPERVISOR_NOT_ACCEPTED")
    history = report["attempts"]
    if not isinstance(history,list) or not 1 <= len(history) <= plan.max_attempts:
        raise ValueError("INVALID_HISTORY")
    expected = {"supervisor.json"}
    failed_files = []
    for i, record in enumerate(history,1):
        name = f"attempt_{i:02d}"
        expected.add(name)
        if record["directory"] != name or record["attempt"] != i:
            raise ValueError("INVALID_ATTEMPT_DIRECTORY")
        decision = next_decision(plan,index,record["started_ns"],history[:i-1])
        if decision["status"] != "OFFLINE_BUDGET_ONLY":
            raise ValueError("INVALID_ATTEMPT_ADMISSION")
        rc = record["returncode"]
        if type(rc) is not int:
            raise ValueError("INVALID_RETURN_CODE")
        dest = root/name
        actual = classify(dest,rc)
        required = "ACCEPTED" if i == len(history) else "RETRY_CONNECTION_LOST"
        if actual != required or record["outcome"] != required:
            raise ValueError("ATTEMPT_EVIDENCE_MISMATCH")
        if inventory(dest)["stored_bytes"] > plan.max_session_bytes:
            raise ValueError("ATTEMPT_BUDGET_EXCEEDED")
        if required == "RETRY_CONNECTION_LOST":
            for p in sorted(dest.rglob("*")):
                if p.is_file():
                    failed_files.append((p.relative_to(root).as_posix(),file_digest(p)))
    if {p.name for p in root.iterdir()} != expected:
        raise ValueError("UNTRACKED_SUPERVISOR_FILES")
    if next_decision(plan,index,now_ns,history)["status"] != "ALREADY_ACCEPTED":
        raise ValueError("INVALID_FINAL_INTERVAL")
    dest = root/history[-1]["directory"]
    audits = list(dest.glob("pilot_*_audit.json"))
    if len(audits) != 1:
        raise ValueError("AUDIT_COUNT")
    session = audits[0].name.removesuffix("_audit.json")
    if not re.fullmatch(r"pilot_[0-9a-f]{32}",session):
        raise ValueError("INVALID_SESSION")
    evidence = inspect_session(dest/session,plan,index)
    last = history[-1]
    if not (last["started_ns"] <= evidence["first_receive_ns"]
            <= evidence["last_receive_ns"] <= last["ended_ns"]):
        raise ValueError("RECEIPT_OUTSIDE_ATTEMPT")
    if report_path.read_bytes() != report_bytes:
        raise ValueError("SUPERVISOR_REPORT_CHANGED")
    failed_digest = hashlib.sha256(json.dumps(failed_files, separators=(",", ":"), ensure_ascii=True).encode("utf-8")).hexdigest()
    evidence = dict(evidence, supervisor_sha256=report_digest,
                    failed_attempts_sha256=failed_digest)
    return dict(status="OFFLINE_VERIFIED", evidence=evidence,
                resources=resources, authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True)
