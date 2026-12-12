"""Offline synthetic producer integration. No broker, CLI or live runner."""
from copy import deepcopy
from coordinador_reanudable_experimental_v2 import ResumableCoordinator
from recursos_captura_desarrollo_v2 import preflight, inventory
from limites_temporales_desarrollo_v2 import attempt_budget
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from manifiesto_captura_desarrollo_v2 import aggregate

class ResumableSyntheticCycle(ResumableCoordinator):
    def __enter__(self):
        super().__enter__()
        try:
            self.target=self.status()["next_future_index"]
            return self
        except BaseException:
            self.__exit__(None,None,None)
            raise

    def step(self,*,usage,synthetic_supervisor):
        self._ready()
        try:
            return self._step(usage,synthetic_supervisor)
        except BaseException:
            self.closed=True
            raise

    def _produce(self,path,budget,journal,producer):
        return producer(path,budget)

    def _can_mark_failed(self):
        return True

    def _step(self,usage,producer):
        j=self._journal()
        v=self.verifier
        plan=j.plan
        index=len(v.blocks)
        stamp=self.now()
        v._identity(j,stamp)
        if j.data["blocks"]!=v.blocks:
            raise ValueError("JOURNAL_PREFIX_MISMATCH")
        if self.target is None or index!=self.target:
            raise ValueError("BOUND_FUTURE_INTERVAL_REQUIRED")
        if plan.position(stamp)!=("WITHIN",index):
            raise ValueError("OUTSIDE_BOUND_INTERVAL")
        start,end=plan.bounds(index)
        if stamp>(start+20)*10**9:
            raise ValueError("ADMISSION_WINDOW_EXPIRED")
        v._inventory()
        v._check_recent()
        preflight(self.registry.root,plan,usage=usage)
        stamp=self.now()
        if plan.position(stamp)!=("WITHIN",index) or stamp>(start+20)*10**9:
            raise ValueError("ADMISSION_WINDOW_EXPIRED")
        budget=attempt_budget(plan,index,stamp,attempt=1)
        if budget["status"]!="OFFLINE_BUDGET_ONLY":
            raise ValueError("BUDGET_REJECTED")
        path=v._path(index)
        if path.exists() or path.is_symlink():
            raise ValueError("UNTRACKED_BLOCK")
        # Separate experimental transition; original Journal.begin stays unchanged.
        running=dict(index=index,bounds=list(plan.bounds(index)),state="RUNNING",
                     reason="SYNTHETIC_RESUME_STARTED")
        j._commit(v.blocks+[running])
        try:
            report=self._produce(path,budget,j,producer)
            if report["status"]!="ACCEPTED":
                raise ValueError("SUPERVISOR_REJECTED")
            fresh=self._journal()
            if fresh.data!=j.data:
                raise ValueError("RUNNING_JOURNAL_CHANGED")
            stamp=self.now()
            if stamp>=end*10**9 or stamp<start*10**9:
                raise ValueError("TERMINAL_DEADLINE_EXPIRED")
            v._inventory(extra=index)
            v._check_recent()
            if inventory(self.registry.root)["stored_bytes"]>plan.max_total_bytes:
                raise ValueError("TOTAL_DISK_BUDGET")
            paths=list(path.glob("supervisor_*"))
            if len(paths)!=1 or not paths[0].is_dir():
                raise ValueError("SUPERVISOR_COUNT")
            before=snapshot(path)
            evidence=self.registry._verified(index,paths[0].name,stamp)
            require_unchanged(before,snapshot(path))
            # Same lock lifetime: reuse the locally verified receipt, never an
            # external cache. Validate all prospective state before persistence.
            receipts=v.receipts+[(index,deepcopy(evidence))]
            summary=aggregate(receipts,plan)
            j.validate_evidence(index,evidence)
            v._check_recent()
            require_unchanged(before,snapshot(path))
            if self._journal().data!=j.data:
                raise ValueError("RUNNING_JOURNAL_CHANGED")
            stamp=self.now()
            if plan.position(stamp)!=("WITHIN",index):
                raise ValueError("TERMINAL_DEADLINE_EXPIRED")
            if stamp<evidence["last_receive_ns"]:
                raise ValueError("TERMINAL_CLOCK_REVERSED")
            j.complete(index,evidence)
            # A committed block remains durable even if this process stops.
            # Independent final reconciliation still reads every COMPLETE.
            require_unchanged(before,snapshot(path))
            if self._journal().data!=j.data:
                raise ValueError("PERSISTED_COMPLETE_MISMATCH")
            v.blocks.append(deepcopy(j.data["blocks"][-1]))
            v.snapshots[index]=before
            v.receipts=receipts
            result=v._report("PROVISIONAL_SPARSE_INCREMENTAL_ONLY",summary)
            self.target=index+1 if index+1<plan.count else None
            return dict(result,status="OFFLINE_SYNTHETIC_RESUME_RECORDED",index=index)
        except Exception:
            # Never overwrite a changed or already committed journal.
            if not self._can_mark_failed():
                raise
            fresh=self._journal()
            if fresh.data==j.data and fresh.data["blocks"][-1]["state"]=="RUNNING":
                fresh.fail(index,"SYNTHETIC_RESUME_UNVERIFIED")
            raise
