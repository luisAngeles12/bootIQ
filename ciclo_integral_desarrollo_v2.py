"""Offline integration seam. No default runner, broker or CLI."""
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
from coordinador_captura_desarrollo_v2 import Coordinator
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from limites_temporales_desarrollo_v2 import attempt_budget

def cycle(root, plan, *, now, usage, synthetic_supervisor):
    coordinator=Coordinator(root,plan)
    registry=EvidenceRegistry(root,plan)
    with CaptureLock(coordinator.lock):
        journal=Journal(coordinator.root,plan)
        admission=coordinator._step_locked(journal,now(),usage=usage)
        if admission["status"]!="OFFLINE_ADMISSION_ONLY":
            return admission
        index=admission["index"]
        start=now()
        budget=attempt_budget(plan,index,start,attempt=1)
        if budget["status"]!="OFFLINE_BUDGET_ONLY":
            return budget
        block=coordinator.root/f"block_{index:04d}"
        if block.exists():
            raise ValueError("UNTRACKED_BLOCK")
        journal.begin(index,start)
        try:
            report=synthetic_supervisor(block,budget)
            if report["status"]!="ACCEPTED":
                journal.fail(index,"SUPERVISOR_"+report["status"])
                return dict(status="SYNTHETIC_REJECTED",index=index)
            paths=list(block.glob("supervisor_*"))
            if len(paths)!=1 or not paths[0].is_dir():
                raise ValueError("SUPERVISOR_COUNT")
            result=registry._record_locked(journal,index,paths[0].name,now())
        except Exception:
            if journal.data["blocks"][-1]["state"]=="RUNNING":
                journal.fail(index,"INTEGRATION_UNVERIFIED")
            raise
        return dict(status="SYNTHETIC_RECORDED",index=index,summary=result["summary"],
                    authorizes_collection=False,coverage_certified=False,
                    authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)
