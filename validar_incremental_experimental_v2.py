"""Offline validation against an existing complete expired diagnostic."""
import argparse
import json
import time
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from registro_captura_desarrollo_v2 import Journal
from plan_captura_desarrollo_v2 import Plan
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from registro_incremental_experimental_v2 import IncrementalVerifier
from manifiesto_captura_desarrollo_v2 import aggregate

def validate(root, *, now_ns, window=4):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")), CaptureLock(DEFAULT_LOCK), CaptureLock(root.with_name(root.name+".coordinator.lock")):
        before=snapshot(root)
        plan=Plan(**json.loads((root/"progress.json").read_text(encoding="utf-8"))["plan"])
        if plan.position(now_ns)[0]!="AFTER":
            raise ValueError("DIAGNOSTIC_NOT_EXPIRED")
        j=Journal(root,plan)
        if len(j.data["blocks"])!=plan.count or any(b["state"]!="COMPLETE" for b in j.data["blocks"]):
            raise ValueError("COMPLETE_DIAGNOSTIC_REQUIRED")
        reg=EvidenceRegistry(root,plan)
        v=IncrementalVerifier(reg,window=window)
        runs=[]
        for i in range(plan.count):
            t=time.perf_counter()
            result=v.advance(j,now_ns)
            runs.append(dict(index=i,seconds=time.perf_counter()-t,summary=result["summary"]))
        t=time.perf_counter()
        final=v.finalize(j,now_ns)
        final_seconds=time.perf_counter()-t
        t=time.perf_counter()
        baseline=aggregate(reg._reconcile(j,now_ns),plan)
        baseline_seconds=time.perf_counter()-t
        if baseline!=final["summary"]:
            raise ValueError("BASELINE_MISMATCH")
        require_unchanged(before,snapshot(root))
        return dict(status="OFFLINE_INCREMENTAL_VALIDATED",window=window,
                    runs=runs,incremental_total_seconds=sum(r["seconds"] for r in runs),
                    final_seconds=final_seconds,baseline_seconds=baseline_seconds,
                    summary=baseline,dataset_unchanged=True,
                    authorizes_collection=False,authorizes_trades=False,
                    authorizes_learning=False,coverage_certified=False,evaluation_sealed=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    p.add_argument("--window",type=int,default=4)
    a=p.parse_args()
    print(json.dumps(validate(a.root,now_ns=time.time_ns(),window=a.window),indent=2,allow_nan=False))
