"""Offline reconstruction of verified evidence after restart.
No capture, journal transitions, cached trust or authorization.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from manifiesto_captura_desarrollo_v2 import aggregate
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from recursos_captura_desarrollo_v2 import inventory

def reconstruct(root,*,now_ns,window=4):
    if type(window) is not int or not 1<=window<=16:
        raise ValueError("INVALID_WINDOW")
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")), CaptureLock(DEFAULT_LOCK), CaptureLock(root.with_name(root.name+".coordinator.lock")):
        before=snapshot(root)
        path=root/"progress.json"
        if not path.is_file() or path.is_symlink():
            raise ValueError("EXISTING_JOURNAL_REQUIRED")
        raw=path.read_bytes()
        plan=Plan(**json.loads(raw)["plan"])
        plan.position(now_ns)
        j=Journal(root,plan)
        if inventory(root)["stored_bytes"]>plan.max_total_bytes:
            raise ValueError("TOTAL_DISK_BUDGET")
        blocks=j.data["blocks"]
        if any(b["state"]=="RUNNING" for b in blocks):
            raise ValueError("UNRESOLVED_RUNNING_BLOCK")
        expected={f"block_{b['index']:04d}" for b in blocks if b["state"]!="MISSED"}
        for entry in root.iterdir():
            if entry.name.startswith("block_") and entry.name not in expected:
                raise ValueError("UNTRACKED_BLOCK")
        registry=EvidenceRegistry(root,plan)
        receipts=registry._reconcile(j,now_ns)
        summary=aggregate(receipts,plan)
        all_snapshots={}
        for b in blocks:
            i=b["index"]
            block=root/f"block_{i:04d}"
            if b["state"]=="MISSED":
                if block.exists() or block.is_symlink():
                    raise ValueError("MISSED_BLOCK_HAS_FILES")
                continue
            if not block.exists():
                if b["state"]=="COMPLETE":
                    raise ValueError("MISSING_COMPLETE_BLOCK")
                # A failure may have occurred before creating any files.
                all_snapshots[i]=None
            else:
                all_snapshots[i]=snapshot(block)
        require_unchanged(before,snapshot(root))
        return dict(status="OFFLINE_MEMORY_RECONSTRUCTED",plan=deepcopy(j.data["plan"]),
                    progress_sha256=hashlib.sha256(raw).hexdigest(),
                    blocks=deepcopy(blocks),receipts=deepcopy(receipts),
                    block_snapshots=all_snapshots,
                    recent_indices=list(all_snapshots)[-window:],
                    next_unrecorded_index=len(blocks) if len(blocks)<plan.count else None,
                    complete_blocks=sum(b["state"]=="COMPLETE" for b in blocks),
                    failed_blocks=sum(b["state"]=="FAILED" for b in blocks),
                    missed_blocks=sum(b["state"]=="MISSED" for b in blocks),
                    summary=summary,dataset_unchanged=True,
                    authorizes_collection=False,authorizes_recovery=False,
                    authorizes_trades=False,authorizes_learning=False,
                    coverage_certified=False,evaluation_sealed=True)
