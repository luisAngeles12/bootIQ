"""Offline coordination only. No broker, subprocess, or collection entrypoint."""
import shutil
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from manifiesto_captura_desarrollo_v2 import inspect_session, aggregate
from recursos_captura_desarrollo_v2 import preflight, inventory
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry

class Coordinator:
    """One transition per call, under a cooperative root lock.

    No producer is started here. A future producer must hold a compatible
    lock throughout its lifetime. Interrupted RUNNING blocks fail closed.
    """
    def __init__(self, root, plan=None):
        self.root = Path(root).resolve()
        self.plan = Plan() if plan is None else plan
        self.lock = self.root.with_name(self.root.name + ".coordinator.lock")

    def reconcile(self, journal, now_ns):
        evidence = []
        for block in journal.data["blocks"]:
            if block["state"] != "COMPLETE":
                continue
            index = block["index"]
            saved = block["evidence"]
            if "supervisor" in saved:
                current = EvidenceRegistry(self.root, self.plan)._verified(
                    index, saved["supervisor"], now_ns)
            else:
                # Legacy direct-session layout, retained for offline compatibility.
                session = saved["session"]
                if not isinstance(session, str) or not session.startswith("pilot_") or not session.replace("_", "").isalnum():
                    raise ValueError("INVALID_SESSION")
                path = self.root / ("block_%04d" % index) / session
                current = inspect_session(path, self.plan, index)
            if current != saved:
                raise ValueError("PERSISTED_EVIDENCE_MISMATCH")
            evidence.append((index, current))
        return aggregate(evidence, self.plan)

    def step(self, now_ns, *, usage=shutil.disk_usage):
        position, index = self.plan.position(now_ns)
        with CaptureLock(self.lock):
            j = Journal(self.root, self.plan)
            return self._step_locked(j, now_ns, usage=usage)

    def _step_locked(self, j, now_ns, *, usage=shutil.disk_usage):
        """Internal admission; caller holds the coordinator root lock."""
        if j.root.resolve() != self.root or j.plan != self.plan:
            raise ValueError("JOURNAL_COORDINATOR_MISMATCH")
        position, index = self.plan.position(now_ns)
        summary = self.reconcile(j, now_ns)
        blocks = j.data["blocks"]
        if blocks and blocks[-1]["state"] in ("RUNNING", "FAILED"):
            return dict(status="STOP_UNRESOLVED_OR_FAILED", summary=summary)
        if position == "BEFORE":
            return dict(status="BEFORE", summary=summary)
        next_index = len(blocks)
        stop = self.plan.count if position == "AFTER" else index
        if next_index > stop and position != "AFTER":
            return dict(status="BLOCK_ALREADY_RECORDED", summary=summary)
        while next_index < stop:
            j.miss(next_index, now_ns)
            next_index += 1
        if position == "AFTER":
            return dict(status="HORIZON_ENDED", summary=summary)
        resources = preflight(self.root, self.plan, usage=usage)
        # Admission is descriptive: do not mark RUNNING or start a producer.
        return dict(status="OFFLINE_ADMISSION_ONLY", index=index,
                    bounds=self.plan.bounds(index), resources=resources,
                    summary=summary, authorizes_trades=False,
                    authorizes_learning=False, evaluation_sealed=True)
