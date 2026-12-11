"""Synthetic-only guarded execution; no broker imports or CLI.

Caller supplies an offline callback. The lock is held continuously from
admission until callback termination. This is not a live pilot entrypoint.
"""
from pathlib import Path
import time
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from validar_admision_piloto_reanudable_v2 import validate_admission

def execute_offline(root,*,index,expected_progress_sha256,synthetic_worker,
                    now=time.time_ns,lock_path=DEFAULT_LOCK):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    with CaptureLock(lock_path):
        admission=validate_admission(root,index=index,
            expected_progress_sha256=expected_progress_sha256,now_ns=now())
        block=root/f"block_{index:04d}"
        if block.is_symlink() or not block.is_dir():
            raise ValueError("EXPECTED_BLOCK_DIRECTORY")
        result=synthetic_worker(block)
        return dict(status="OFFLINE_GUARDED_WORKER_FINISHED",index=index,
                    admission=admission,result=result,
                    authorizes_collection=False,authorizes_trades=False,
                    authorizes_learning=False,evaluation_sealed=True)
