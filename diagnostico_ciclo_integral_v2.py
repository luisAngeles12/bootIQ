"""Single-block diagnostic only; never authorizes C.8 or trading."""
import argparse
import json
import shutil
import time
from pathlib import Path
from dataclasses import asdict
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from plan_captura_desarrollo_v2 import Plan
from ciclo_integral_desarrollo_v2 import cycle
from supervisor_intravela_v2 import supervise
from cobertura_desarrollo_v2 import inspect_coverage
from limites_temporales_desarrollo_v2 import NS

def diagnostic(root, *, seconds=300):
    if type(seconds) is not int or seconds not in (300,780):
        raise ValueError("INVALID_DIAGNOSTIC_DURATION")
    from config import MODO_CUENTA
    if MODO_CUENTA!="PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    root=Path(root)
    if root.exists() or root.is_symlink():
        raise ValueError("NEW_DIAGNOSTIC_ROOT_REQUIRED")
    start=(time.time_ns()//NS//900)*900
    plan=Plan(start=start,end=start+900,max_attempts=1)
    def passive(block,budget):
        remaining=(budget["deadline_ns"]-time.time_ns())//NS
        required = 420 if seconds == 300 else 870
        if remaining<required or (seconds==780 and budget["seconds"]<seconds):
            return dict(status="STOP_INSUFFICIENT_DIAGNOSTIC_TIME")
        return supervise(block,seconds,attempts=1,
                         total_timeout=min(seconds+300,remaining-10))
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")):
        result=cycle(root,plan,now=time.time_ns,usage=shutil.disk_usage,
                     synthetic_supervisor=passive)
        if result["status"]!="SYNTHETIC_RECORDED":
            return dict(status="DIAGNOSTIC_NOT_ACCEPTED",cycle=result,plan=asdict(plan),
                        authorizes_collection=False,authorizes_trades=False,
                        authorizes_learning=False,evaluation_sealed=True)
        paths=list(root.glob("block_0000/supervisor_*/attempt_01/pilot_*"))
        sessions=[p for p in paths if p.is_dir()]
        if len(sessions)!=1:
            raise ValueError("DIAGNOSTIC_SESSION_COUNT")
        coverage=inspect_coverage(sessions[0],plan,0)
    return dict(status="INTEGRAL_DIAGNOSTIC_VERIFIED",plan=asdict(plan),
                cycle=result,coverage=coverage,coverage_certified=False,
                authorizes_collection=False,authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    p.add_argument("--seconds",type=int,choices=(300,780),default=300)
    p.add_argument("--confirm-practice-diagnostic",action="store_true",required=True)
    a=p.parse_args()
    report=diagnostic(a.root,seconds=a.seconds)
    print(json.dumps(report,indent=2,allow_nan=False))
    if report["status"]!="INTEGRAL_DIAGNOSTIC_VERIFIED":
        raise SystemExit(1)
