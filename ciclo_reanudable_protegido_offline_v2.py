"""Offline integration only. Synchronous synthetic worker; no broker or CLI."""
import hashlib
from contextlib import ExitStack
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from ciclo_reanudable_experimental_v2 import ResumableSyntheticCycle
from verificador_reanudable_experimental_v2 import ResumableVerifier
from ejecutar_piloto_protegido_offline_v2 import execute_offline

class GuardedSyntheticCycle(ResumableSyntheticCycle):
    def __init__(self,root,plan,*,now,window=4,lock_path=DEFAULT_LOCK):
        super().__init__(root,plan,now=now,window=window)
        self.lock_path=lock_path
        self.pilot_stack=None

    def __enter__(self):
        if self.closed or self.stack is not None:
            raise RuntimeError("COORDINATOR_NOT_REUSABLE")
        stack=ExitStack()
        try:
            stack.enter_context(CaptureLock(self.lock_path.with_name(".intravela_v2.supervisor.lock")))
            stack.enter_context(CaptureLock(self.registry.lock))
            self._acquire_pilot()
            if not (self.registry.root/"progress.json").is_file():
                raise ValueError("EXISTING_JOURNAL_REQUIRED")
            self.verifier=ResumableVerifier(self.registry,self._journal(),self.now(),window=self.window)
            self.stack=stack
            self.target=self.status()["next_future_index"]
            return self
        except BaseException:
            self.closed=True
            self.stack=None
            try:
                self._release_pilot()
            finally:
                stack.close()
            raise

    def _acquire_pilot(self):
        if self.pilot_stack is not None:
            raise RuntimeError("PILOT_ALREADY_HELD")
        stack=ExitStack()
        stack.enter_context(CaptureLock(self.lock_path))
        self.pilot_stack=stack

    def _release_pilot(self):
        if self.pilot_stack is not None:
            stack,self.pilot_stack=self.pilot_stack,None
            stack.close()

    def _can_mark_failed(self):
        return self.pilot_stack is not None

    def _produce(self,path,budget,journal,producer):
        # Persisted RUNNING already exists. Create only its own directory.
        path.mkdir(exist_ok=False)
        digest=hashlib.sha256(journal.path.read_bytes()).hexdigest()
        index=journal.data["blocks"][-1]["index"]
        self._release_pilot()
        try:
            report=execute_offline(self.registry.root,index=index,
                expected_progress_sha256=digest,now=self.now,lock_path=self.lock_path,
                synthetic_worker=lambda block:producer(block,budget))
        finally:
            # If reacquisition fails, leave RUNNING unresolved; never mark FAILED
            # or reconcile evidence without exclusive access.
            self._acquire_pilot()
        return report["result"]

    def __exit__(self,typ,value,tb):
        try:
            self._release_pilot()
        finally:
            super().__exit__(typ,value,tb)
        return False
