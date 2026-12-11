"""Explicit offline journal recovery; no broker, scheduler or capture authority."""
import hashlib
import json
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from registro_reanudacion_experimental_v2 import restart_plan
from benchmark_reconciliacion_v2 import snapshot, require_unchanged

def persist(root,*,now_ns,expected_progress_sha256):
    """Explicit caller confirmation of original progress digest is required.

    No separate transaction file: journal replacement is the only commit point.
    An unresolved atomic-write temp is deliberately not recovered automatically.
    """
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
        digest=hashlib.sha256(raw).hexdigest()
        if digest!=expected_progress_sha256:
            raise ValueError("PROGRESS_DIGEST_MISMATCH")
        plan=Plan(**json.loads(raw)["plan"])
        journal=Journal(root,plan)
        registry=EvidenceRegistry(root,plan)
        proposal=restart_plan(journal,registry,now_ns)
        require_unchanged(before,snapshot(root))
        proposed=proposal["proposed_blocks"]
        # Only the last unresolved RUNNING may change; all other prior
        # entries must remain byte-for-byte equivalent as structured data.
        original=journal.data["blocks"]
        for i,old in enumerate(original):
            expected=dict(old,state="FAILED",reason="INTERRUPTED_UNVERIFIED") if old["state"]=="RUNNING" else old
            if proposed[i]!=expected:
                raise ValueError("PRIOR_BLOCK_CHANGED")
        for block in proposed[len(original):]:
            if block["state"]!="MISSED":
                raise ValueError("INVALID_RESTART_APPEND")
        if proposal["transitions"]:
            journal._commit(proposed)
        reread=Journal(root,plan)
        if reread.data!=journal.data or reread.data["blocks"]!=proposed:
            raise ValueError("PERSISTED_RESTART_MISMATCH")
        after=snapshot(root)
        # No existing evidence or other files may change, even failed partials.
        before_other={k:v for k,v in before.items() if k!="progress.json"}
        after_other={k:v for k,v in after.items() if k!="progress.json"}
        require_unchanged(before_other,after_other)
        return dict(status="OFFLINE_RESTART_TRANSITIONS_PERSISTED",
                    original_progress_sha256=digest,
                    progress_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    transitions=proposal["transitions"],
                    next_future_index=proposal["next_future_index"],
                    next_future_start=proposal["next_future_start"],
                    verified=proposal["verified"],evidence_unchanged=True,
                    authorizes_collection=False,authorizes_recovery=False,
                    authorizes_trades=False,authorizes_learning=False,
                    coverage_certified=False,evaluation_sealed=True)
