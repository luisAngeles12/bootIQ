"""Offline coordinator for existing terminal evidence; never launches a producer.
All cooperative locks are held for the lifetime of the context.
No live capture or automatic recovery authority.
"""
from contextlib import ExitStack
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from verificador_reanudable_experimental_v2 import ResumableVerifier
from recursos_captura_desarrollo_v2 import inventory

class ResumableCoordinator:
    def __init__(self,root,plan,*,now,window=4):
        self.registry=EvidenceRegistry(root,plan)
        self.now=now
        self.window=window
        self.stack=None
        self.verifier=None
        self.closed=False

    def __enter__(self):
        if self.closed or self.stack is not None:
            raise RuntimeError("COORDINATOR_NOT_REUSABLE")
        stack=ExitStack()
        try:
            for path in (DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock"),
                         DEFAULT_LOCK,self.registry.lock):
                stack.enter_context(CaptureLock(path))
            if not (self.registry.root/"progress.json").is_file():
                raise ValueError("EXISTING_JOURNAL_REQUIRED")
            j=self._journal()
            self.verifier=ResumableVerifier(self.registry,j,self.now(),window=self.window)
            self.stack=stack
            return self
        except BaseException:
            self.closed=True
            stack.close()
            raise

    def _journal(self):
        if inventory(self.registry.root)["stored_bytes"]>self.registry.plan.max_total_bytes:
            raise ValueError("TOTAL_DISK_BUDGET")
        return Journal(self.registry.root,self.registry.plan)

    def _ready(self):
        if self.closed or self.stack is None or self.verifier.closed:
            raise RuntimeError("COORDINATOR_CLOSED")

    def status(self):
        self._ready()
        try:
            j=self._journal()
            stamp=self.now()
            self.verifier._identity(j,stamp)
            if j.data["blocks"]!=self.verifier.blocks:
                raise ValueError("JOURNAL_PREFIX_MISMATCH")
            self.verifier._inventory()
            self.verifier._check_recent()
            position,index=j.plan.position(stamp)
            next_index=len(j.data["blocks"])
            candidate=(next_index if position=="BEFORE" else
                       max(next_index,index+1) if position=="WITHIN" else j.plan.count)
            return dict(status="OFFLINE_RESUME_STATUS_ONLY",horizon_position=position,
                        next_future_index=candidate if candidate<j.plan.count else None,
                        recorded_blocks=next_index,planned_blocks=j.plan.count,
                        authorizes_collection=False,authorizes_recovery=False,
                        authorizes_trades=False,authorizes_learning=False,
                        coverage_certified=False,evaluation_sealed=True)
        except BaseException:
            self.closed=True
            raise

    def record_elapsed_missed(self):
        """Append exactly one elapsed, absent interval; never rewrite history."""
        self._ready()
        try:
            j=self._journal()
            stamp=self.now()
            self.verifier._identity(j,stamp)
            if j.data["blocks"]!=self.verifier.blocks:
                raise ValueError("JOURNAL_PREFIX_MISMATCH")
            self.verifier._inventory()
            self.verifier._check_recent()
            i=len(j.data["blocks"])
            _,end=j.plan.bounds(i)
            if stamp<end*10**9:
                raise ValueError("BLOCK_NOT_ELAPSED")
            p=self.registry.root/f"block_{i:04d}"
            if p.exists() or p.is_symlink():
                raise ValueError("UNTRACKED_BLOCK")
            # Explicit experimental append bypasses the original stop after FAILED.
            b=dict(index=i,bounds=list(j.plan.bounds(i)),state="MISSED",
                   reason="ELAPSED_WITHOUT_CAPTURE")
            j._commit(j.data["blocks"]+[b])
            return self.verifier.advance(j,stamp)
        except BaseException:
            self.closed=True
            raise

    def finalize(self):
        self._ready()
        try:
            return self.verifier.finalize(self._journal(),self.now())
        finally:
            self.closed=True

    def __exit__(self,typ,value,tb):
        self.closed=True
        if self.stack is not None:
            stack,self.stack=self.stack,None
            return stack.__exit__(typ,value,tb)
        return False
