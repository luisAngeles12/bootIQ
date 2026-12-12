"""Offline C8 scheduling rehearsal. No broker, orders or learning.
Only temporary synthetic journals; never opens a user dataset.
"""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from coordinador_c8_offline_v2 import prepare, C8OfflineCoordinator, validate_proposal
from plan_c8_propuesto_v2 import propose
from auditar_cobertura_c8_v2 import audit_c8

NS=10**9

def rehearsal(emit=print):
    start=1797206400
    proposal=propose(start,now=start-60)
    plan=validate_proposal(proposal)
    clock=[(start-60)*NS]
    checkpoints=[0,96,960,1824,1920]
    with TemporaryDirectory(prefix="c8_rehearsal_") as tmp:
        root=Path(tmp)/"dataset"
        lock=Path(tmp)/"pilot.lock"
        digest=prepare(root,proposal,now_ns=clock[0],lock_path=lock,
                       usage=lambda _:SimpleNamespace(free=100*1024**3))
        history=[]
        for n in checkpoints:
            clock[0]=((start-60) if n==0 else (start+n*900))*NS
            with C8OfflineCoordinator(root,proposal,now=lambda:clock[0],
                      expected_progress_sha256=digest,lock_path=lock) as engine:
                status=engine.status()
                if status["recorded_blocks"]!=n:
                    raise AssertionError("CHECKPOINT_COUNT_MISMATCH")
                if any(b["state"]!="MISSED" for b in engine.verifier.blocks):
                    raise AssertionError("UNEXPECTED_CAPTURE")
                progress=dict(recorded_blocks=n,planned_blocks=plan.count,
                              next_future_index=engine.target,
                              simulated_clock=True)
                history.append(progress)
                emit(json.dumps(progress))
            digest=hashlib.sha256((root/"progress.json").read_bytes()).hexdigest()
        result=audit_c8(root,proposal,now_ns=clock[0],
                        expected_progress_sha256=digest,lock_path=lock)
        if result["missed_blocks"]!=1920 or result["coverage"]["proposed_threshold_met"]:
            raise AssertionError("INVALID_EMPTY_HORIZON")
        return dict(status="C8_OFFLINE_SCHEDULING_REHEARSAL_ONLY",
                    checkpoints=history,missed_blocks=result["missed_blocks"],
                    coverage=result["coverage"],evidence_unchanged=result["evidence_unchanged"],
                    authorizes_collection=False,authorizes_trades=False,
                    authorizes_learning=False,evaluation_sealed=True)

if __name__=="__main__":
    print(json.dumps(rehearsal(emit=lambda s:print(s,flush=True)),indent=2,allow_nan=False))
