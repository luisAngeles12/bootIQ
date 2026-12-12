"""Experimental passive PRACTICE diagnostic only; no orders or learning.
No CLI or automatic restart. Caller must explicitly prepare a diagnostic journal.
"""
import hashlib
import shutil
import time
from ciclo_reanudable_protegido_offline_v2 import GuardedSyntheticCycle
from supervisor_intravela_v2 import supervise
from recuperacion_unificada_offline_v2 import UnifiedOfflineCycle

class PassiveResumeCycle(UnifiedOfflineCycle):
    def __init__(self,root,plan,*,resume_sha256=None):
        if plan.count!=4 or plan.block_seconds!=900 or plan.max_attempts!=1:
            raise ValueError("FOUR_BLOCK_DIAGNOSTIC_REQUIRED")
        super().__init__(root,plan,now=time.time_ns,expected_progress_sha256=resume_sha256)

    def __enter__(self):
        from config import MODO_CUENTA
        if MODO_CUENTA!="PRACTICE":
            raise RuntimeError("PRACTICE_REQUIRED")
        if self.expected_progress_sha256 is None:
            return GuardedSyntheticCycle.__enter__(self)
        return super().__enter__()

    def step(self):
        result=super().step(usage=shutil.disk_usage,synthetic_supervisor=None)
        return dict(result,status="PASSIVE_RESUME_DIAGNOSTIC_RECORDED")

    def _produce(self,path,budget,journal,producer):
        from config import MODO_CUENTA
        if MODO_CUENTA!="PRACTICE":
            raise RuntimeError("PRACTICE_REQUIRED")
        if producer is not None:
            raise ValueError("UNEXPECTED_PRODUCER")
        path.mkdir(exist_ok=False)
        raw=journal.path.read_bytes()
        digest=hashlib.sha256(raw).hexdigest()
        index=journal.data["blocks"][-1]["index"]
        remaining=(budget["deadline_ns"]-self.now())//10**9
        if remaining<870 or budget["seconds"]<780:
            raise ValueError("INSUFFICIENT_DIAGNOSTIC_TIME")
        self._release_pilot()
        try:
            return supervise(path,780,attempts=1,total_timeout=remaining-10,
                             resume_index=index,resume_sha256=digest)
        finally:
            self._acquire_pilot()
