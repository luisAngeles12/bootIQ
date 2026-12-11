"""Four consecutive passive diagnostic blocks using experimental incremental cycle."""
import argparse
import json
import shutil
import time
from dataclasses import asdict
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from plan_captura_desarrollo_v2 import Plan
from ciclo_incremental_experimental_v2 import ExperimentalCycle
from supervisor_intravela_v2 import supervise
from cobertura_desarrollo_v2 import inspect_coverage
from limites_temporales_desarrollo_v2 import NS
from almacenar_intravela_v2 import atomic_json
from heartbeat_diagnostico_v2 import Heartbeat
from heartbeat_periodico_v2 import PeriodicHeartbeat

def diagnostic(root, *, start):
    from config import MODO_CUENTA
    if MODO_CUENTA != "PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    if type(start) is not int or start <= 0 or start % 900:
        raise ValueError("INVALID_DIAGNOSTIC_START")
    root = Path(root)
    if root.exists() or root.is_symlink():
        raise ValueError("NEW_DIAGNOSTIC_ROOT_REQUIRED")
    plan = Plan(start=start, end=start+3600, max_attempts=1)
    experimental = ExperimentalCycle(root,plan,window=4)
    results = []
    final_reconciliation_seconds = None
    def report(status):
        result = dict(status=status, plan=asdict(plan), blocks=results,
                      sufficient_blocks=sum(b.get("sufficient",False) for b in results),
                      final_reconciliation_seconds=final_reconciliation_seconds,
                      coverage_certified=False, authorizes_collection=False,
                      authorizes_trades=False, authorizes_learning=False,
                      evaluation_sealed=True)
        if root.is_dir():
            atomic_json(root/"diagnostic_report.json",result)
        return result
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")):
        if root.exists() or root.is_symlink():
            raise ValueError("NEW_DIAGNOSTIC_ROOT_REQUIRED")
        # Sibling telemetry is outside the evidence registry and has one writer
        # under the existing supervisor lock. Never reuse an old heartbeat.
        worker=PeriodicHeartbeat(Heartbeat(root.with_name(root.name+".heartbeat.json")),interval=10)
        worker.start()
        finished=False
        try:
            for index in range(plan.count):
                worker.phase("WAITING",index=index)
                begin,end = plan.bounds(index)
                target = (begin+2)*NS
                now = time.time_ns()
                if target-now > 900*NS:
                    return report("STOP_START_TOO_FAR")
                if now < target:
                    time.sleep((target-now)/NS)
                now = time.time_ns()
                if not begin*NS <= now <= (begin+20)*NS:
                    return report("STOP_MISSED_DIAGNOSTIC_BLOCK")
                worker.phase("ADMISSION",index=index)
                supervisor_seconds = None
                admission_seconds = None
                tick=time.monotonic()
                def passive(block,budget):
                    nonlocal supervisor_seconds, admission_seconds
                    worker.phase("CAPTURE",index=index)
                    admission_seconds=time.monotonic()-tick
                    remaining=(end*NS-time.time_ns())//NS
                    if (budget["deadline_ns"] != end*NS or remaining < 870
                            or budget["seconds"] < 780):
                        return dict(status="STOP_INSUFFICIENT_DIAGNOSTIC_TIME")
                    before=time.monotonic()
                    try:
                        outcome=supervise(block,780,attempts=1,total_timeout=remaining-10)
                        worker.phase("VERIFYING",index=index)
                        return outcome
                    finally:
                        supervisor_seconds=time.monotonic()-before
                try:
                    result=experimental.step(now=time.time_ns,usage=shutil.disk_usage,
                                             synthetic_supervisor=passive)
                except BaseException:
                    report("STOP_INCREMENTAL_EXCEPTION")
                    raise
                elapsed=time.monotonic()-tick
                if result["status"] != "EXPERIMENTAL_CYCLE_RECORDED" or result["index"] != index:
                    results.append(dict(index=index,status=result["status"],cycle_seconds=elapsed))
                    return report("STOP_DIAGNOSTIC_CYCLE")
                sessions=[p for p in root.glob(f"block_{index:04d}/supervisor_*/attempt_01/pilot_*") if p.is_dir()]
                if len(sessions)!=1:
                    raise ValueError("DIAGNOSTIC_SESSION_COUNT")
                before=time.monotonic()
                coverage=inspect_coverage(sessions[0],plan,index)
                coverage_seconds=time.monotonic()-before
                # Includes registry reconciliation, persistence and cycle overhead.
                post_supervisor_seconds=(max(0.0,elapsed-admission_seconds-supervisor_seconds)
                                         if admission_seconds is not None and supervisor_seconds is not None else None)
                results.append(dict(index=index,status="CONNECTED_DIAGNOSTIC_RECORDED",
                                    sufficient=coverage["sufficient"],coverage=coverage,
                                    cumulative=result["summary"],cycle_seconds=elapsed,
                                    admission_seconds=admission_seconds,
                                    supervisor_seconds=supervisor_seconds,
                                    post_supervisor_seconds=post_supervisor_seconds,
                                    coverage_seconds=coverage_seconds))
                report("DIAGNOSTIC_IN_PROGRESS")
            worker.phase("WAITING")
            # Final audit requires the original horizon to have elapsed.
            remaining=plan.end*NS-time.time_ns()
            if remaining>0:
                time.sleep(remaining/NS)
            before=time.monotonic()
            worker.phase("FINAL_AUDIT")
            final=experimental.finalize(time.time_ns())
            if final["status"]!="EXPERIMENTAL_FINAL_VERIFIED":
                raise ValueError("FINAL_INCREMENTAL_STATUS")
            summary=final["summary"]
            final_reconciliation_seconds=time.monotonic()-before
            if summary["verified_blocks"] != plan.count:
                raise ValueError("DIAGNOSTIC_BLOCK_COUNT")
            if summary["records"] != sum(b["coverage"]["evidence"]["records"] for b in results):
                raise ValueError("DIAGNOSTIC_RECORD_COUNT")
            worker.close("FINISHED")
            finished=True
            return report("INCREMENTAL_MULTIBLOCK_DIAGNOSTIC_VERIFIED")
        finally:
            if not finished:
                worker.close("STOPPED")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    p.add_argument("--start",required=True,type=int,help="Explicit UTC epoch aligned to 900 seconds")
    p.add_argument("--confirm-practice-diagnostic",action="store_true",required=True)
    a=p.parse_args()
    result=diagnostic(a.root,start=a.start)
    print(json.dumps(result,indent=2,allow_nan=False))
    if result["status"] != "INCREMENTAL_MULTIBLOCK_DIAGNOSTIC_VERIFIED":
        raise SystemExit(1)
