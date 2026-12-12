"""Synthetic structural benchmark only. No broker, real market evidence or capture."""
import hashlib
import json
import tempfile
import time
import tracemalloc
from pathlib import Path
from unittest.mock import patch
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from recuperacion_unificada_offline_v2 import UnifiedOfflineCycle
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from recursos_captura_desarrollo_v2 import inventory

def benchmark():
    plan=Plan(start=1796860800,end=1796860800+1920*900,max_attempts=1)
    with tempfile.TemporaryDirectory(prefix="bootiq_scale_synthetic_") as tmp:
        base=Path(tmp)
        root=base/"dataset"
        j=Journal(root,plan)
        lock=base/"pilot.lock"
        blocks=[]
        receipts={}
        # Sparse one-file stand-ins: deliberately not valid market sessions.
        for i in range(1800):
            start,end=plan.bounds(i)
            state="MISSED" if i%20==0 else "FAILED" if i%20==1 else "COMPLETE"
            b=dict(index=i,bounds=[start,end],state=state,reason="SYNTHETIC_ONLY")
            if state!="MISSED":
                p=root/f"block_{i:04d}"
                p.mkdir()
                (p/"synthetic").write_bytes(str(i).encode())
            if state=="COMPLETE":
                e=dict(first_receive_ns=(start+2)*10**9,last_receive_ns=(end-2)*10**9,
                    records=1,stored_bytes=100,session=f"pilot_{i:032x}",
                    supervisor=f"supervisor_{i:032x}",manifest_sha256=f"{i+1:064x}")
                b["evidence"]=e
                receipts[i]=e
            blocks.append(b)
        j._commit(blocks)
        j.begin(1800,(plan.bounds(1800)[0]+2)*10**9)
        partial=root/"block_1800"
        partial.mkdir()
        (partial/"synthetic").write_bytes(b"interrupted")
        before=snapshot(root)
        digest=hashlib.sha256(j.path.read_bytes()).hexdigest()
        clock=[(plan.bounds(1850)[0]+2)*10**9]
        calls=[]
        def verified(reg,i,s,t):
            calls.append(i)
            if s!=receipts[i]["supervisor"]:
                raise ValueError("SYNTHETIC_SUPERVISOR_MISMATCH")
            return dict(receipts[i])
        tracemalloc.start()
        try:
            with patch.object(EvidenceRegistry,"_verified",verified):
                tick=time.perf_counter()
                with UnifiedOfflineCycle(root,plan,now=lambda:clock[0],expected_progress_sha256=digest,lock_path=lock) as engine:
                    initial=time.perf_counter()-tick
                    if engine.target!=1851 or len(engine.verifier.blocks)!=1850 or len(calls)!=len(receipts):
                        raise ValueError("SYNTHETIC_RECOVERY_MISMATCH")
                    if engine.verifier.blocks[1800]["state"]!="FAILED":
                        raise ValueError("SYNTHETIC_INTERRUPTION_MISMATCH")
                    clock[0]=plan.end*10**9
                    increments=[]
                    for i in range(1850,1920):
                        tick=time.perf_counter()
                        engine.record_elapsed_missed()
                        increments.append(time.perf_counter()-tick)
                    tick=time.perf_counter()
                    final=engine.finalize()
                    final_seconds=time.perf_counter()-tick
                    if len(calls)!=2*len(receipts):
                        raise ValueError("SYNTHETIC_RECONCILIATION_COUNT")
                    if (final["complete_blocks"],final["failed_blocks"],final["missed_blocks"])!=(1620,91,209):
                        raise ValueError("SYNTHETIC_FINAL_COUNTS")
            peak=tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        after=snapshot(root)
        require_unchanged({k:v for k,v in before.items() if k!="progress.json"},
                          {k:v for k,v in after.items() if k!="progress.json"})
        return dict(status="SYNTHETIC_STRUCTURAL_SCALE_ONLY",planned_blocks=plan.count,
            initial_recorded_blocks=1801,recovered_recorded_blocks=1850,
            initial_seconds=initial,incremental_steps=len(increments),
            incremental_total_seconds=sum(increments),incremental_max_seconds=max(increments),
            final_seconds=final_seconds,python_peak_bytes=peak,
            journal_bytes=j.path.stat().st_size,filesystem_bytes=inventory(root)["stored_bytes"],
            synthetic_complete_blocks=final["complete_blocks"],failed_blocks=final["failed_blocks"],
            missed_blocks=final["missed_blocks"],synthetic_verified_calls=len(calls),
            evidence_unchanged=True,semantic_verification_mocked=True,
            limitations=["Small placeholder files, not real capture volume","tracemalloc overhead included",
                         "Incremental timing measures MISSED transitions only"],
            authorizes_collection=False,authorizes_recovery=False,authorizes_trades=False,
            authorizes_learning=False,coverage_certified=False,evaluation_sealed=True)

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
