"""Offline ingestion of existing supervisor evidence, never starts capture."""
import re
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
from registro_captura_desarrollo_v2 import Journal
from recursos_captura_desarrollo_v2 import inventory
from reconciliar_supervisor_desarrollo_v2 import reconcile_supervisor
from manifiesto_captura_desarrollo_v2 import aggregate
from plan_captura_desarrollo_v2 import Plan

class EvidenceRegistry:
    """Separate offline registry; caller must ensure producers are stopped.
    Does not authorize collection or promote data to independent evaluation.
    """
    def __init__(self, root, plan=None):
        root = Path(root)
        if root.is_symlink():
            raise ValueError("INVALID_ROOT")
        self.root = root.resolve()
        self.plan = Plan() if plan is None else plan
        self.lock = self.root.with_name(self.root.name+".coordinator.lock")

    def _verified(self, index, supervisor, now_ns):
        if not isinstance(supervisor, str) or not re.fullmatch(r"supervisor_[0-9a-f]{32}",supervisor):
            raise ValueError("INVALID_SUPERVISOR_ID")
        path = self.root / f"block_{index:04d}" / supervisor
        result = reconcile_supervisor(path,self.plan,index,now_ns)
        return dict(result["evidence"], supervisor=supervisor)

    def _reconcile(self, j, now_ns):
        evidence = []
        for block in j.data["blocks"]:
            if block["state"] == "COMPLETE":
                saved = block["evidence"]
                current = self._verified(block["index"],saved["supervisor"],now_ns)
                if saved != current:
                    raise ValueError("PERSISTED_EVIDENCE_MISMATCH")
                evidence.append((block["index"],current))
        return evidence

    def record(self, index, supervisor, now_ns):
        """Accept only a previously RUNNING block, using existing files.
        An interrupted or failed validation is not implicitly recovered.
        """
        self.plan.bounds(index)
        self.plan.position(now_ns)
        with CaptureLock(self.lock):
            j = Journal(self.root,self.plan)
            return self._record_locked(j,index,supervisor,now_ns)

    def _record_locked(self, j, index, supervisor, now_ns):
        """Internal transaction; caller must hold this registry's root lock."""
        self.plan.bounds(index)
        self.plan.position(now_ns)
        if j.root.resolve() != self.root or j.plan != self.plan:
            raise ValueError("JOURNAL_REGISTRY_MISMATCH")
        blocks = j.data["blocks"]
        if not blocks or blocks[-1]["index"] != index or blocks[-1]["state"] != "RUNNING":
            raise RuntimeError("NO_RUNNING_BLOCK")
        if inventory(self.root)["stored_bytes"] > self.plan.max_total_bytes:
            raise ValueError("TOTAL_DISK_BUDGET")
        prior = self._reconcile(j,now_ns)
        evidence = self._verified(index,supervisor,now_ns)
        summary = aggregate(prior+[(index,evidence)],self.plan)
        j.complete(index,evidence)
        return dict(status="OFFLINE_RECORDED",summary=summary,
                    authorizes_trades=False,authorizes_learning=False,
                    evaluation_sealed=True)

    def verify_registry(self, now_ns):
        self.plan.position(now_ns)
        with CaptureLock(self.lock):
            j = Journal(self.root,self.plan)
            if inventory(self.root)["stored_bytes"] > self.plan.max_total_bytes:
                raise ValueError("TOTAL_DISK_BUDGET")
            return aggregate(self._reconcile(j,now_ns),self.plan)
