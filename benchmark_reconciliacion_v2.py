"""Experimental offline benchmark; snapshots are ephemeral, not authorization."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from registro_captura_desarrollo_v2 import Journal
from plan_captura_desarrollo_v2 import Plan
from recursos_captura_desarrollo_v2 import inventory
from manifiesto_captura_desarrollo_v2 import aggregate

def snapshot(root):
    root=Path(root)
    inventory(root)
    result={}
    for p in sorted(root.rglob("*")):
        name=p.relative_to(root).as_posix()
        if p.is_dir():
            result[name]=("directory",)
        elif p.is_file():
            h=hashlib.sha256()
            size=0
            with p.open("rb") as f:
                for chunk in iter(lambda:f.read(1024*1024),b""):
                    size+=len(chunk)
                    h.update(chunk)
            result[name]=("file",size,h.hexdigest())
        else:
            raise ValueError("UNSUPPORTED_ENTRY")
    inventory(root)
    return result

def require_unchanged(expected,current):
    if expected!=current:
        raise ValueError("SNAPSHOT_CHANGED")

def benchmark(root, *, now_ns, repeats=3):
    if type(repeats) is not int or not 1<=repeats<=10:
        raise ValueError("INVALID_REPEATS")
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")), CaptureLock(DEFAULT_LOCK), CaptureLock(root.with_name(root.name+".coordinator.lock")):
        initial=snapshot(root)
        plan=Plan(**json.loads((root/"progress.json").read_text(encoding="utf-8"))["plan"])
        j=Journal(root,plan)
        if plan.position(now_ns)[0]!="AFTER" or len(j.data["blocks"])!=plan.count or any(b["state"]!="COMPLETE" for b in j.data["blocks"]):
            raise ValueError("COMPLETE_EXPIRED_DIAGNOSTIC_REQUIRED")
        registry=EvidenceRegistry(root,plan)
        runs=[]
        baseline=None
        for _ in range(repeats):
            t=time.perf_counter()
            summary=aggregate(registry._reconcile(j,now_ns),plan)
            full=time.perf_counter()-t
            if baseline is not None and summary!=baseline:
                raise ValueError("SUMMARY_CHANGED")
            baseline=summary
            t=time.perf_counter()
            require_unchanged(initial,snapshot(root))
            fast=time.perf_counter()-t
            runs.append(dict(full_seconds=full,snapshot_seconds=fast,speedup=full/fast if fast else None))
        return dict(status="OFFLINE_BENCHMARK_ONLY",summary=baseline,runs=runs,
                    snapshot_entries=len(initial),snapshot_bytes=sum(v[1] for v in initial.values() if v[0]=="file"),
                    authorizes_collection=False,authorizes_trades=False,authorizes_learning=False,
                    coverage_certified=False,evaluation_sealed=True,
                    limitations=["Cooperative locks only; external concurrent writers excluded",
                                 "Ephemeral byte equality to fully verified baseline; not standalone semantic verification",
                                 "Still linear in accumulated bytes per snapshot; not a solution for unbounded admission"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    p.add_argument("--repeats",type=int,default=3)
    a=p.parse_args()
    print(json.dumps(benchmark(a.root,now_ns=time.time_ns(),repeats=a.repeats),indent=2,allow_nan=False))
