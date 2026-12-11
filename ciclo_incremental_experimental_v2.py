"""Experimental offline integration; injected synthetic producer only.
Caller must exclude external writers. No broker, CLI or collection authority.
Only consecutive complete blocks; interruption or missed block stops the instance.
"""
from copy import deepcopy
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
from coordinador_captura_desarrollo_v2 import Coordinator
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from registro_captura_desarrollo_v2 import Journal
from registro_incremental_experimental_v2 import IncrementalVerifier
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from manifiesto_captura_desarrollo_v2 import aggregate
from recursos_captura_desarrollo_v2 import inventory
from limites_temporales_desarrollo_v2 import attempt_budget

class ExperimentalCycle:
    def __init__(self,root,plan,*,window=4):
        if Path(root).is_symlink():
            raise ValueError("INVALID_ROOT")
        self.registry=EvidenceRegistry(root,plan)
        self.verifier=IncrementalVerifier(self.registry,window=window)
        self.coordinator=Coordinator(root,plan)
        self.closed=False

    def step(self,*,now,usage,synthetic_supervisor):
        if self.closed:
            raise RuntimeError("CYCLE_CLOSED")
        try:
            return self._step(now,usage,synthetic_supervisor)
        except BaseException:
            self.closed=True
            raise

    def _step(self,now,usage,producer):
        reg=self.registry
        v=self.verifier
        plan=reg.plan
        with CaptureLock(reg.lock):
            j=Journal(reg.root,plan)
            t=now()
            blocks=v._check(j,t)
            index=len(v._receipts)
            if len(blocks)!=index or plan.position(t)!=("WITHIN",index):
                raise ValueError("CONSECUTIVE_BLOCK_REQUIRED")
            def cached(journal,stamp):
                v._check(journal,stamp)
                for k,expected in v._snapshots[-v.window:]:
                    require_unchanged(expected,snapshot(v._path(k)))
                return aggregate(v._receipts,plan)
            # Instance-local override, never modifies original coordinator class.
            self.coordinator.reconcile=cached
            admission=self.coordinator._step_locked(j,t,usage=usage)
            if admission["status"]!="OFFLINE_ADMISSION_ONLY" or admission["index"]!=index:
                raise ValueError("ADMISSION_REJECTED")
            start=now()
            budget=attempt_budget(plan,index,start,attempt=1)
            if budget["status"]!="OFFLINE_BUDGET_ONLY":
                raise ValueError("BUDGET_REJECTED")
            block=v._path(index)
            if block.exists() or block.is_symlink():
                raise ValueError("UNTRACKED_BLOCK")
            j.begin(index,start)
            try:
                report=producer(block,budget)
                if report["status"]!="ACCEPTED":
                    raise ValueError("SUPERVISOR_REJECTED")
                paths=list(block.glob("supervisor_*"))
                if len(paths)!=1 or not paths[0].is_dir():
                    raise ValueError("SUPERVISOR_COUNT")
                stamp=now()
                v._check(j,stamp)
                if inventory(reg.root)["stored_bytes"]>plan.max_total_bytes:
                    raise ValueError("TOTAL_DISK_BUDGET")
                for k,expected in v._snapshots[-v.window:]:
                    require_unchanged(expected,snapshot(v._path(k)))
                before=snapshot(block)
                current=reg._verified(index,paths[0].name,stamp)
                require_unchanged(before,snapshot(block))
                receipts=v._receipts+[(index,deepcopy(current))]
                summary=aggregate(receipts,plan)
                j.complete(index,current)
                v._receipts=receipts
                v._snapshots.append((index,before))
            except Exception:
                if j.data["blocks"][-1]["state"]=="RUNNING":
                    j.fail(index,"EXPERIMENTAL_INTEGRATION_UNVERIFIED")
                raise
            return dict(status="EXPERIMENTAL_CYCLE_RECORDED",index=index,summary=summary,
                        authorizes_collection=False,authorizes_trades=False,
                        authorizes_learning=False,coverage_certified=False,evaluation_sealed=True)

    def finalize(self,now_ns):
        if self.closed:
            raise RuntimeError("CYCLE_CLOSED")
        self.closed=True
        with CaptureLock(self.registry.lock):
            j=Journal(self.registry.root,self.registry.plan)
            if inventory(self.registry.root)["stored_bytes"]>self.registry.plan.max_total_bytes:
                raise ValueError("TOTAL_DISK_BUDGET")
            return self.verifier.finalize(j,now_ns)
