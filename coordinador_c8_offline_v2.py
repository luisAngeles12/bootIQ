"""C8 offline design harness. No connected producer or capture authority."""
from pathlib import Path
import hashlib
from copy import deepcopy
from almacenar_intravela_v2 import atomic_json
from recursos_captura_desarrollo_v2 import preflight
import shutil
from plan_c8_propuesto_v2 import propose
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from recuperacion_unificada_offline_v2 import UnifiedOfflineCycle
from bloqueo_intravela_v2 import CaptureLock

def validate_proposal(proposal):
    if not isinstance(proposal,dict):
        raise ValueError("INVALID_PROPOSAL")
    expected=propose(proposal["plan"]["start"],now=proposal["proposed_at"])
    if proposal!=expected:
        raise ValueError("PROPOSAL_MISMATCH")
    return Plan(**expected["plan"])

def prepare(root,proposal,*,now_ns,lock_path,usage=shutil.disk_usage):
    plan=validate_proposal(proposal)
    root=Path(root)
    lock_path=Path(lock_path)
    if root.is_symlink():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    if plan.position(now_ns)[0]!="BEFORE":
        raise ValueError("HORIZON_ALREADY_STARTED")
    with CaptureLock(lock_path.with_name(".intravela_v2.supervisor.lock")), CaptureLock(lock_path), CaptureLock(root.with_name(root.name+".coordinator.lock")):
        if root.exists():
            raise ValueError("NEW_OFFLINE_ROOT_REQUIRED")
        j=Journal(root,plan)
        preflight(root,plan,usage=usage)
        atomic_json(root/"c8_proposal.json",proposal)
        return hashlib.sha256(j.path.read_bytes()).hexdigest()

class C8OfflineCoordinator(UnifiedOfflineCycle):
    """Explicit proposal and journal digest required. Only elapsed MISSED
    transitions and offline reconciliation; no producer entry point."""
    def __init__(self,root,proposal,*,now,expected_progress_sha256,lock_path):
        plan=validate_proposal(proposal)
        if not isinstance(expected_progress_sha256,str) or len(expected_progress_sha256)!=64:
            raise ValueError("EXPLICIT_DIGEST_REQUIRED")
        self.proposal=deepcopy(proposal)
        super().__init__(root,plan,now=now,expected_progress_sha256=expected_progress_sha256,lock_path=Path(lock_path))

    def _journal(self):
        import json
        path=self.registry.root/"c8_proposal.json"
        if not path.is_file() or path.is_symlink():
            raise ValueError("C8_PROPOSAL_REQUIRED")
        if json.loads(path.read_text(encoding="utf-8"))!=self.proposal:
            raise ValueError("C8_PERSISTED_PROPOSAL_MISMATCH")
        return super()._journal()

    def step(self,*args,**kwargs):
        raise RuntimeError("C8_CAPTURE_NOT_AUTHORIZED")

    def _produce(self,*args,**kwargs):
        raise RuntimeError("C8_CAPTURE_NOT_AUTHORIZED")
