"""Offline experimental recovery; no connection, producer or capture authority."""
import hashlib
from copy import deepcopy
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from ciclo_reanudable_protegido_offline_v2 import GuardedSyntheticCycle
from verificador_reanudable_experimental_v2 import ResumableVerifier
from registro_reanudacion_experimental_v2 import _plan_verified
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from manifiesto_captura_desarrollo_v2 import aggregate
from contextlib import ExitStack

class UnifiedOfflineCycle(GuardedSyntheticCycle):
    """Verify once at entry, persist only recovery transitions, retain locks.
    No externally supplied receipts or persistent trusted cache.
    """
    def __init__(self,root,plan,*,now,expected_progress_sha256,window=4,lock_path=DEFAULT_LOCK):
        super().__init__(root,plan,now=now,window=window,lock_path=lock_path)
        self.expected_progress_sha256=expected_progress_sha256
        self.recovery=None

    def __enter__(self):
        if self.closed or self.stack is not None:
            raise RuntimeError("COORDINATOR_NOT_REUSABLE")
        stack=ExitStack()
        try:
            stack.enter_context(CaptureLock(self.lock_path.with_name(".intravela_v2.supervisor.lock")))
            stack.enter_context(CaptureLock(self.registry.lock))
            self._acquire_pilot()
            path=self.registry.root/"progress.json"
            if not path.is_file() or path.is_symlink():
                raise ValueError("EXISTING_JOURNAL_REQUIRED")
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=self.expected_progress_sha256:
                raise ValueError("PROGRESS_DIGEST_MISMATCH")
            before=snapshot(self.registry.root)
            j=self._journal()
            original=deepcopy(j.data)
            stamp=self.now()
            j.plan.position(stamp)
            receipts=self.registry._reconcile(j,stamp)
            stamp=self.now()
            proposal=_plan_verified(j,self.registry,stamp,receipts)
            require_unchanged(before,snapshot(self.registry.root))
            if path.read_bytes()!=raw:
                raise ValueError("JOURNAL_CHANGED")
            proposed=proposal["proposed_blocks"]
            for i,old in enumerate(original["blocks"]):
                expected=dict(old,state="FAILED",reason="INTERRUPTED_UNVERIFIED") if old["state"]=="RUNNING" else old
                if proposed[i]!=expected:
                    raise ValueError("PRIOR_BLOCK_CHANGED")
            if any(b["state"]!="MISSED" for b in proposed[len(original["blocks"]):]):
                raise ValueError("INVALID_RESTART_APPEND")
            # Validate all resulting inventory before committing.
            candidate=dict(original,blocks=proposed)
            j.validate(candidate)
            v=ResumableVerifier.__new__(ResumableVerifier)
            if type(self.window) is not int or not 1<=self.window<=16:
                raise ValueError("INVALID_WINDOW")
            v.registry=self.registry
            v.window=self.window
            v.closed=False
            v.blocks=deepcopy(proposed)
            v.receipts=deepcopy(receipts)
            v.snapshots={}
            v._inventory()
            for b in v.blocks:
                v.snapshots[b["index"]]=v._snapshot(b)
            if v.receipts!=[(b["index"],b["evidence"]) for b in v.blocks if b["state"]=="COMPLETE"]:
                raise ValueError("RECOVERY_RECEIPT_MISMATCH")
            aggregate(v.receipts,j.plan)
            require_unchanged(before,snapshot(self.registry.root))
            if proposal["transitions"]:
                j._commit(proposed)
            if self._journal().data!=candidate:
                raise ValueError("PERSISTED_RESTART_MISMATCH")
            after=snapshot(self.registry.root)
            require_unchanged({k:x for k,x in before.items() if k!="progress.json"},
                              {k:x for k,x in after.items() if k!="progress.json"})
            self.verifier=v
            self.stack=stack
            # Fresh clock after all verification and persistence, not stale proposal.
            self.target=self.status()["next_future_index"]
            self.recovery=dict(status="OFFLINE_UNIFIED_RECOVERY_ONLY",
                transitions=proposal["transitions"],next_future_index=self.target,
                progress_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                verified=proposal["verified"],evidence_unchanged=True,
                authorizes_collection=False,authorizes_recovery=False,
                authorizes_trades=False,authorizes_learning=False,
                coverage_certified=False,evaluation_sealed=True)
            return self
        except BaseException:
            self.closed=True
            self.stack=None
            try:
                self._release_pilot()
            finally:
                stack.close()
            raise
