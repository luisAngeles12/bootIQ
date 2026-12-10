"""Offline registry coverage audit; no producer or collection authorization."""
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from registro_captura_desarrollo_v2 import Journal
from recursos_captura_desarrollo_v2 import inventory
from cobertura_desarrollo_v2 import inspect_coverage, summarize

def audit_registry(root, plan, now_ns):
    registry=EvidenceRegistry(root,plan)
    plan.position(now_ns)
    with CaptureLock(registry.lock):
        journal=Journal(registry.root,plan)
        if inventory(registry.root)["stored_bytes"]>plan.max_total_bytes:
            raise ValueError("TOTAL_DISK_BUDGET")
        verified=registry._reconcile(journal,now_ns)
        results=[]
        for index,evidence in verified:
            base=registry.root/f"block_{index:04d}"/evidence["supervisor"]
            paths=list(base.glob("attempt_*/"+evidence["session"]))
            if len(paths)!=1 or not paths[0].is_dir():
                raise ValueError("COVERAGE_SESSION_COUNT")
            result=inspect_coverage(paths[0],plan,index)
            if any(evidence.get(k)!=v for k,v in result["evidence"].items()):
                raise ValueError("COVERAGE_EVIDENCE_MISMATCH")
            results.append(result)
        if registry._reconcile(journal,now_ns)!=verified:
            raise ValueError("REGISTRY_CHANGED")
        return dict(summary=summarize(results,plan),blocks=results,
                    authorizes_collection=False,coverage_certified=False,
                    authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)
