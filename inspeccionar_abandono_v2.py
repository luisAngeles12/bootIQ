"""Inspect an existing diagnostic without resuming or altering its journal.
Lock acquisition changes lock metadata only. Heartbeat age is informational.
"""
import argparse
import hashlib
import json
import time
from contextlib import ExitStack
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from manifiesto_captura_desarrollo_v2 import aggregate
from benchmark_reconciliacion_v2 import snapshot, require_unchanged

def inspect(root,*,now_ns):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    flags=dict(authorizes_collection=False,authorizes_trades=False,
               authorizes_learning=False,coverage_certified=False,evaluation_sealed=True,
               authorizes_recovery=False)
    with ExitStack() as stack:
        for path in (DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock"),
                     DEFAULT_LOCK,root.with_name(root.name+".coordinator.lock")):
            try:
                stack.enter_context(CaptureLock(path))
            except RuntimeError as exc:
                if str(exc)!="CAPTURE_LOCK_UNAVAILABLE":
                    raise
                return dict(status="LOCK_UNAVAILABLE_NO_INTERVENTION",lock=path.name,**flags)
        before=snapshot(root)
        progress=root/"progress.json"
        if not progress.is_file() or progress.is_symlink():
            raise ValueError("EXISTING_JOURNAL_REQUIRED")
        raw=progress.read_bytes()
        plan=Plan(**json.loads(raw)["plan"])
        position,index=plan.position(now_ns)
        j=Journal(root,plan)
        blocks=j.data["blocks"]
        verified=aggregate(EvidenceRegistry(root,plan)._reconcile(j,now_ns),plan)
        heartbeat_path=root.with_name(root.name+".heartbeat.json")
        heartbeat=dict(status="ABSENT")
        if heartbeat_path.is_symlink():
            raise ValueError("INVALID_HEARTBEAT_PATH")
        if heartbeat_path.exists():
            try:
                h=json.loads(heartbeat_path.read_text(encoding="utf-8"))
                if (h["version"]!=1 or h["status"]!="INFORMATIONAL_ONLY"
                    or h["phase"] not in ("WAITING","ADMISSION","CAPTURE","VERIFYING","FINAL_AUDIT","STOPPED","FINISHED")
                    or type(h["wall_ns"]) is not int or h["wall_ns"]<=0
                    or any(h.get(k) is not False for k in ("authorizes_collection","authorizes_trades","authorizes_learning","coverage_certified"))
                    or h.get("evaluation_sealed") is not True):
                    raise ValueError("INVALID_HEARTBEAT")
                heartbeat=dict(status="INFORMATIONAL_ONLY",phase=h["phase"],
                               age_seconds=(now_ns-h["wall_ns"])/1e9,
                               index=h.get("index"),run_id=h.get("run_id"))
            except (ValueError,KeyError,TypeError,UnicodeError):
                heartbeat=dict(status="INVALID_INFORMATIONAL_TELEMETRY")
        last=blocks[-1]["state"] if blocks else None
        status=("UNRESOLVED_RUNNING_REVIEW_REQUIRED" if last=="RUNNING" else
                "FAILED_REVIEW_REQUIRED" if last=="FAILED" else
                "NO_RUNNING_BLOCK")
        require_unchanged(before,snapshot(root))
        return dict(status=status,locks_acquired=True,horizon_position=position,
                    current_index=index,last_state=last,heartbeat=heartbeat,
                    progress_sha256=hashlib.sha256(raw).hexdigest(),
                    verified=verified,dataset_unchanged=True,**flags)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    a=p.parse_args()
    print(json.dumps(inspect(a.root,now_ns=time.time_ns()),indent=2,allow_nan=False))
