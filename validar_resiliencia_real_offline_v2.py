"""Offline replay of recovered diagnostic evidence; never contacts broker."""
import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
import inspeccionar_abandono_v2 as inspection
import persistir_reanudacion_experimental_v2 as persistence
import reconstruir_memoria_incremental_v2 as reconstruction
import coordinador_reanudable_experimental_v2 as coordinator

def validate(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    now=time.time_ns()
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")), CaptureLock(DEFAULT_LOCK), CaptureLock(root.with_name(root.name+".coordinator.lock")):
        before=snapshot(root)
        with tempfile.TemporaryDirectory(prefix="bootiq_resilience_") as tmp, ExitStack() as stack:
            base=Path(tmp)
            dest=base/"dataset"
            shutil.copytree(root,dest)
            require_unchanged(before,snapshot(dest))
            lock=base/"offline.lock"
            for module in (inspection,persistence,reconstruction,coordinator):
                stack.enter_context(patch.object(module,"DEFAULT_LOCK",lock))
            plan=Plan(**json.loads((dest/"progress.json").read_text(encoding="utf-8"))["plan"])
            if plan.position(now)[0]!="AFTER":
                raise ValueError("EXPIRED_SOURCE_REQUIRED")
            original=Journal(dest,plan).data
            states=[b["state"] for b in original["blocks"]]
            if states!=["COMPLETE","COMPLETE","FAILED"] or plan.count!=4:
                raise ValueError("EXPECTED_RECOVERED_FOUR_BLOCK_DIAGNOSTIC")
            started=time.perf_counter()
            inspected=inspection.inspect(dest,now_ns=now)
            if inspected["status"]!="FAILED_REVIEW_REQUIRED":
                raise ValueError("EXPECTED_FAILED_REVIEW")
            persisted=persistence.persist(dest,now_ns=now,expected_progress_sha256=inspected["progress_sha256"])
            if persisted["transitions"]!=[dict(index=3,state="MISSED")]:
                raise ValueError("EXPECTED_MISSED_TRANSITION")
            if persisted["next_future_index"] is not None:
                raise ValueError("EXPIRED_HORIZON_RESUME")
            rebuilt=reconstruction.reconstruct(dest,now_ns=now)
            if rebuilt["blocks"][:3]!=original["blocks"]:
                raise ValueError("PRIOR_BLOCKS_CHANGED")
            with coordinator.ResumableCoordinator(dest,plan,now=lambda:now) as engine:
                final=engine.finalize()
            if (final["complete_blocks"],final["failed_blocks"],final["missed_blocks"])!=(2,1,1):
                raise ValueError("FINAL_STATE_COUNTS")
            if not (inspected["verified"]==persisted["verified"]==rebuilt["summary"]==final["summary"]):
                raise ValueError("RECONCILIATION_MISMATCH")
            after=snapshot(dest)
            require_unchanged({k:v for k,v in before.items() if k!="progress.json"},
                              {k:v for k,v in after.items() if k!="progress.json"})
            elapsed=time.perf_counter()-started
            result=dict(status="OFFLINE_REAL_RESILIENCE_VERIFIED",
                        source_states=states,final_states=[b["state"] for b in rebuilt["blocks"]],
                        transitions=persisted["transitions"],summary=final["summary"],
                        complete_blocks=2,failed_blocks=1,missed_blocks=1,
                        next_future_index=None,elapsed_seconds=elapsed,
                        evidence_unchanged=True,source_unchanged=True,
                        authorizes_collection=False,authorizes_recovery=False,
                        authorizes_trades=False,authorizes_learning=False,
                        coverage_certified=False,evaluation_sealed=True)
        require_unchanged(before,snapshot(root))
        return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    a=p.parse_args()
    print(json.dumps(validate(a.root),indent=2,allow_nan=False))
