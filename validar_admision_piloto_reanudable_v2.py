"""Offline admission guard, to be called under the pilot OS lock.
Does not acquire locks, launch capture or contact a broker.
"""
import hashlib
import json
from pathlib import Path
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal

def validate_admission(root,*,index,expected_progress_sha256,now_ns):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    path=root/"progress.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("EXISTING_JOURNAL_REQUIRED")
    if path.with_suffix(".tmp").exists():
        raise ValueError("UNRESOLVED_JOURNAL_TEMP")
    raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=expected_progress_sha256:
        raise ValueError("ADMISSION_JOURNAL_CHANGED")
    data=json.loads(raw)
    plan=Plan(**data["plan"])
    journal=Journal(root,plan)
    if journal.data!=data or path.read_bytes()!=raw:
        raise ValueError("ADMISSION_JOURNAL_CHANGED")
    blocks=data["blocks"]
    if type(index) is not int or not blocks or index!=len(blocks)-1:
        raise ValueError("ADMISSION_INDEX_MISMATCH")
    if blocks[-1]["state"]!="RUNNING":
        raise ValueError("ADMISSION_NOT_RUNNING")
    if plan.position(now_ns)!=("WITHIN",index):
        raise ValueError("ADMISSION_OUTSIDE_INTERVAL")
    start,_=plan.bounds(index)
    if now_ns>(start+20)*10**9:
        raise ValueError("ADMISSION_WINDOW_EXPIRED")
    return dict(status="OFFLINE_ADMISSION_GUARD_VERIFIED",index=index,
                progress_sha256=digest,authorizes_collection=False,
                authorizes_trades=False,authorizes_learning=False,
                evaluation_sealed=True)
