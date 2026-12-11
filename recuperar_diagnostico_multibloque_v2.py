"""Offline recovery of expired four-block diagnostics; never resumes capture."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from recursos_captura_desarrollo_v2 import inventory
from manifiesto_captura_desarrollo_v2 import aggregate
from almacenar_intravela_v2 import atomic_json

def recover(root, *, now_ns):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")), CaptureLock(DEFAULT_LOCK), CaptureLock(root.with_name(root.name+".coordinator.lock")):
        inventory(root)
        path=root/"progress.json"
        original=path.read_bytes()
        plan=Plan(**json.loads(original)["plan"])
        if plan.count!=4 or plan.block_seconds!=900 or plan.max_attempts!=1:
            raise ValueError("NOT_FOUR_BLOCK_DIAGNOSTIC")
        if plan.position(now_ns)[0]!="AFTER":
            raise ValueError("DIAGNOSTIC_NOT_EXPIRED")
        j=Journal(root,plan)
        blocks=j.data["blocks"]
        if not blocks or blocks[-1]["state"]!="RUNNING":
            raise ValueError("NO_INTERRUPTED_BLOCK")
        registry=EvidenceRegistry(root,plan)
        verified=aggregate(registry._reconcile(j,now_ns),plan)
        index=blocks[-1]["index"]
        partial=[]
        block=root/f"block_{index:04d}"
        for p in sorted(block.rglob("*.part")):
            h=hashlib.sha256()
            size=0
            with p.open("rb") as f:
                for chunk in iter(lambda:f.read(1024*1024),b""):
                    size+=len(chunk)
                    h.update(chunk)
            partial.append(dict(path=p.relative_to(root).as_posix(),bytes=size,sha256=h.hexdigest()))
        dest=root/"interruption_recovery.json"
        if dest.exists() or dest.with_suffix(".tmp").exists():
            raise ValueError("RECOVERY_REPORT_EXISTS")
        result=dict(status="RECOVERY_PREPARED",interrupted_index=index,
                    original_progress_sha256=hashlib.sha256(original).hexdigest(),
                    original_progress=json.loads(original), verified=verified,
                    partial_files=partial,partial_certified=False,
                    authorizes_collection=False,authorizes_trades=False,
                    authorizes_learning=False,coverage_certified=False,evaluation_sealed=True)
        atomic_json(dest,result)
        if not j.recover():
            raise RuntimeError("RECOVERY_TRANSITION_FAILED")
        result["status"]="INTERRUPTION_RECORDED"
        atomic_json(dest,result)
        return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    p.add_argument("--confirm-recovery",action="store_true",required=True)
    a=p.parse_args()
    print(json.dumps(recover(a.root,now_ns=time.time_ns()),indent=2,allow_nan=False))
