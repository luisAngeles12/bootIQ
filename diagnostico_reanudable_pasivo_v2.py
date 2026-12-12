"""One-hour passive PRACTICE diagnostic; never trades or learns."""
import argparse
import json
import time
import uuid
import hashlib
import sys
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from persistir_reanudacion_experimental_v2 import persist
from ciclo_reanudable_pasivo_v2 import PassiveResumeCycle
from heartbeat_diagnostico_v2 import Heartbeat
from heartbeat_periodico_v2 import PeriodicHeartbeat

NS=10**9

def diagnostic(root,*,start=None,resume_sha256=None):
    from config import MODO_CUENTA
    if MODO_CUENTA!="PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    root=Path(root)
    if root.is_symlink():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    if (start is None)==(resume_sha256 is None):
        raise ValueError("CHOOSE_START_OR_RESUME")
    if start is not None:
        if type(start) is not int or start<=0 or start%900:
            raise ValueError("INVALID_DIAGNOSTIC_START")
        plan=Plan(start=start,end=start+3600,max_attempts=1)
        with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")), CaptureLock(DEFAULT_LOCK), CaptureLock(root.with_name(root.name+".coordinator.lock")):
            if root.exists():
                raise ValueError("NEW_DIAGNOSTIC_ROOT_REQUIRED")
            delta=start*NS-time.time_ns()
            if not 0<delta<=900*NS:
                raise ValueError("START_MUST_BE_NEXT_FUTURE_INTERVAL")
            Journal(root,plan)
        recovery=None
        expected_target=0
        expected_digest=hashlib.sha256((root/"progress.json").read_bytes()).hexdigest()
    else:
        path=root/"progress.json"
        if not path.is_file() or path.is_symlink():
            raise ValueError("EXISTING_JOURNAL_REQUIRED")
        plan=Plan(**json.loads(path.read_text(encoding="utf-8"))["plan"])
        if plan!=Plan(start=plan.start,end=plan.start+3600,max_attempts=1) or plan.start%900:
            raise ValueError("FOUR_BLOCK_DIAGNOSTIC_REQUIRED")
        recovery=persist(root,now_ns=time.time_ns(),expected_progress_sha256=resume_sha256)
        expected_target=recovery["next_future_index"]
        expected_digest=recovery["progress_sha256"]
    # Each invocation owns a distinct informational heartbeat outside the dataset.
    # Prior heartbeat files remain untouched.
    with PassiveResumeCycle(root,plan) as engine:
        if hashlib.sha256((root/"progress.json").read_bytes()).hexdigest()!=expected_digest:
            raise ValueError("JOURNAL_CHANGED_BEFORE_COORDINATOR")
        if engine.target!=expected_target:
            raise ValueError("RESUME_TARGET_CHANGED")
        worker=PeriodicHeartbeat(Heartbeat(root.with_name(root.name+".heartbeat."+uuid.uuid4().hex+".json")),interval=10)
        worker.start()
        finished=False
        results=[]
        try:
            while engine.target is not None:
                index=engine.target
                begin,end=plan.bounds(index)
                worker.phase("WAITING",index=index)
                remaining=(begin+2)*NS-time.time_ns()
                if remaining>902*NS:
                    raise ValueError("START_TOO_FAR")
                if remaining>0:
                    time.sleep(remaining/NS)
                worker.check()
                while len(engine.verifier.blocks)<index:
                    engine.record_elapsed_missed()
                worker.phase("CAPTURE",index=index)
                tick=time.monotonic()
                result=engine.step()
                worker.phase("VERIFYING",index=index)
                results.append(dict(index=index,cycle_seconds=time.monotonic()-tick,summary=result["summary"]))
            worker.phase("WAITING")
            remaining=plan.end*NS-time.time_ns()
            if remaining>900*NS:
                raise ValueError("FINAL_WAIT_TOO_FAR")
            if remaining>0:
                time.sleep(remaining/NS)
            while len(engine.verifier.blocks)<plan.count:
                engine.record_elapsed_missed()
            worker.phase("FINAL_AUDIT")
            tick=time.monotonic()
            final=engine.finalize()
            full=final["complete_blocks"]==plan.count
            result=dict(final,status=("PASSIVE_RESUME_DIAGNOSTIC_FINAL_VERIFIED" if full else
                                     "PASSIVE_RESUME_DIAGNOSTIC_PARTIAL_RECONCILED"),
                        all_blocks_completed=full,
                        recovery=recovery,new_blocks=results,
                        final_reconciliation_seconds=time.monotonic()-tick)
            worker.close("FINISHED")
            finished=True
            return result
        finally:
            if not finished:
                primary=sys.exc_info()[0]
                try:
                    worker.close("STOPPED")
                except Exception as exc:
                    if primary is None:
                        raise
                    print(f"HEARTBEAT_CLOSE_FAILED: {exc!r}",file=sys.stderr)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--start",type=int)
    mode.add_argument("--resume-sha256")
    p.add_argument("--confirm-practice-diagnostic",action="store_true",required=True)
    a=p.parse_args()
    print(json.dumps(diagnostic(a.root,start=a.start,resume_sha256=a.resume_sha256),indent=2,allow_nan=False))
