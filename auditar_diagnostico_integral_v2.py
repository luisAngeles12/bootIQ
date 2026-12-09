"""Offline audit of a completed, isolated diagnostic supervisor session."""
import argparse
import json
from pathlib import Path
from plan_captura_desarrollo_v2 import Plan
from reconciliar_supervisor_desarrollo_v2 import reconcile_supervisor
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK

def audit_diagnostic(path):
    path=Path(path).resolve()
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")):
        with CaptureLock(DEFAULT_LOCK):
            report=json.loads((path/"supervisor.json").read_text(encoding="utf-8"))
            history=report["attempts"]
            if not history:
                raise ValueError("EMPTY_DIAGNOSTIC")
            start=history[0]["started_ns"]//10**9
            plan=Plan(start=start,end=start+900)
            result=reconcile_supervisor(path,plan,0,history[-1]["ended_ns"])
            return dict(result,status="DIAGNOSTIC_VERIFIED",
                        authorizes_collection=False,coverage_certified=False)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session",type=Path)
    print(json.dumps(audit_diagnostic(parser.parse_args().session),indent=2))
