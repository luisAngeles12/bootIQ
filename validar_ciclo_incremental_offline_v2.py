"""Replay already captured evidence into a temporary dataset, with no broker."""
import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from manifiesto_captura_desarrollo_v2 import aggregate
from plan_captura_desarrollo_v2 import Plan
from ciclo_incremental_experimental_v2 import ExperimentalCycle

def validate(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")), CaptureLock(DEFAULT_LOCK), CaptureLock(root.with_name(root.name+".coordinator.lock")):
        before=snapshot(root)
        plan=Plan(**json.loads((root/"progress.json").read_text(encoding="utf-8"))["plan"])
        now_ns=time.time_ns()
        if plan.position(now_ns)[0]!="AFTER":
            raise ValueError("EXPIRED_SOURCE_REQUIRED")
        j=Journal(root,plan)
        if len(j.data["blocks"])!=plan.count or any(b["state"]!="COMPLETE" for b in j.data["blocks"]):
            raise ValueError("COMPLETE_SOURCE_REQUIRED")
        registry=EvidenceRegistry(root,plan)
        baseline=aggregate(registry._reconcile(j,now_ns),plan)
        runs=[]
        with tempfile.TemporaryDirectory(prefix="bootiq_replay_") as tmp:
            dest=Path(tmp)/"dataset"
            cycle=ExperimentalCycle(dest,plan)
            for index in range(plan.count):
                begin,end=plan.bounds(index)
                source=root/f"block_{index:04d}"
                saved=j.data["blocks"][index]["evidence"]
                report=json.loads((source/saved["supervisor"]/"supervisor.json").read_text(encoding="utf-8"))
                clock=[report["attempts"][0]["started_ns"]]
                copy_seconds=[None]
                admission_seconds=[None]
                started=time.perf_counter()
                def producer(block,budget):
                    admission_seconds[0]=time.perf_counter()-started
                    t=time.perf_counter()
                    shutil.copytree(source,block)
                    require_unchanged(snapshot(source),snapshot(block))
                    copy_seconds[0]=time.perf_counter()-t
                    clock[0]=report["attempts"][-1]["ended_ns"]
                    return {"status":"ACCEPTED"}
                result=cycle.step(now=lambda:clock[0],usage=shutil.disk_usage,synthetic_supervisor=producer)
                elapsed=time.perf_counter()-started
                runs.append(dict(index=index,admission_seconds=admission_seconds[0],copy_seconds=copy_seconds[0],
                                 post_seconds=max(0.0,elapsed-admission_seconds[0]-copy_seconds[0]),
                                 cycle_seconds=elapsed,summary=result["summary"]))
            started=time.perf_counter()
            final=cycle.finalize(now_ns)
            final_seconds=time.perf_counter()-started
            if final["summary"]!=baseline:
                raise ValueError("REPLAY_BASELINE_MISMATCH")
            replay=Journal(dest,plan)
            if replay.data!=j.data:
                raise ValueError("REPLAY_JOURNAL_MISMATCH")
        require_unchanged(before,snapshot(root))
        return dict(status="OFFLINE_CYCLE_REPLAY_VERIFIED",runs=runs,summary=baseline,
                    final_seconds=final_seconds,source_unchanged=True,
                    clock="RECORDED_ATTEMPT_TIMES_NOT_LIVE",authorizes_collection=False,
                    authorizes_trades=False,authorizes_learning=False,coverage_certified=False,evaluation_sealed=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    a=p.parse_args()
    print(json.dumps(validate(a.root),indent=2,allow_nan=False))
