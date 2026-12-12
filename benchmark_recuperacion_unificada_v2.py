"""Offline paired recovery benchmark on independent temporary copies."""
import argparse
import hashlib
import json
import shutil
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from ciclo_reanudable_protegido_offline_v2 import GuardedSyntheticCycle
from recuperacion_unificada_offline_v2 import UnifiedOfflineCycle
import persistir_reanudacion_experimental_v2 as persistence

def benchmark(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    root=root.resolve()
    now=time.time_ns()
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")), CaptureLock(DEFAULT_LOCK), CaptureLock(root.with_name(root.name+".coordinator.lock")):
        before=snapshot(root)
        raw=(root/"progress.json").read_bytes()
        plan=Plan(**json.loads(raw)["plan"])
        if plan.position(now)[0]!="AFTER":
            raise ValueError("EXPIRED_SOURCE_REQUIRED")
        if not any(b["state"]=="COMPLETE" for b in json.loads(raw)["blocks"]):
            raise ValueError("COMPLETE_EVIDENCE_REQUIRED")
        digest=hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory(prefix="bootiq_bench_") as tmp:
            base=Path(tmp)
            results={}
            journals={}
            original=EvidenceRegistry._reconcile
            for mode in ("legacy","unified"):
                dest=base/mode
                shutil.copytree(root,dest)
                require_unchanged(before,snapshot(dest))
                lock=base/(mode+".lock")
                calls=[]
                def counted(reg,j,t):
                    calls.append(t)
                    return original(reg,j,t)
                started=time.perf_counter()
                with patch.object(EvidenceRegistry,"_reconcile",counted), patch.object(persistence,"DEFAULT_LOCK",lock):
                    if mode=="legacy":
                        recovery=persistence.persist(dest,now_ns=now,expected_progress_sha256=digest)
                        engine=GuardedSyntheticCycle(dest,plan,now=lambda:now,lock_path=lock)
                    else:
                        engine=UnifiedOfflineCycle(dest,plan,now=lambda:now,expected_progress_sha256=digest,lock_path=lock)
                    with engine:
                        if mode=="unified":
                            recovery=engine.recovery
                        if engine.target is not None:
                            raise ValueError("UNEXPECTED_FUTURE_TARGET")
                        initial_seconds=time.perf_counter()-started
                        initial_calls=len(calls)
                        if initial_calls!=(2 if mode=="legacy" else 1):
                            raise ValueError("INITIAL_RECONCILIATION_COUNT")
                        tick=time.perf_counter()
                        final=engine.finalize()
                        final_seconds=time.perf_counter()-tick
                        if len(calls)!=initial_calls+1:
                            raise ValueError("FINAL_RECONCILIATION_COUNT")
                after=snapshot(dest)
                require_unchanged({k:v for k,v in before.items() if k!="progress.json"},
                                  {k:v for k,v in after.items() if k!="progress.json"})
                journals[mode]=(dest/"progress.json").read_bytes()
                results[mode]=dict(initial_seconds=initial_seconds,initial_reconciliations=initial_calls,
                    final_seconds=final_seconds,final_reconciliations=len(calls)-initial_calls,
                    transitions=recovery["transitions"],summary=final["summary"],
                    states=[b["state"] for b in Journal(dest,plan).data["blocks"]])
            if journals["legacy"]!=journals["unified"]:
                raise ValueError("JOURNAL_PARITY_MISMATCH")
            for key in ("summary","states","transitions"):
                if results["legacy"][key]!=results["unified"][key]:
                    raise ValueError("RECOVERY_PARITY_MISMATCH")
        require_unchanged(before,snapshot(root))
        return dict(status="OFFLINE_UNIFIED_BENCHMARK_VERIFIED",results=results,
            initial_speedup=results["legacy"]["initial_seconds"]/results["unified"]["initial_seconds"],
            source_unchanged=True,journal_parity=True,evidence_unchanged=True,
            authorizes_collection=False,authorizes_recovery=False,authorizes_trades=False,
            authorizes_learning=False,coverage_certified=False,evaluation_sealed=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    print(json.dumps(benchmark(p.parse_args().root),indent=2,allow_nan=False))
