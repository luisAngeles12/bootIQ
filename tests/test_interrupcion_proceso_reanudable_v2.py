"""Real subprocess termination, synthetic evidence, no broker."""
import hashlib
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
import coordinador_reanudable_experimental_v2 as coordinator
import persistir_reanudacion_experimental_v2 as persistence
import reconstruir_memoria_incremental_v2 as reconstruction

WORKER = r"""
import sys,time
from pathlib import Path
from plan_captura_desarrollo_v2 import Plan
import coordinador_reanudable_experimental_v2 as c
from ciclo_reanudable_experimental_v2 import ResumableSyntheticCycle
from types import SimpleNamespace
root,lock,ready=map(Path,sys.argv[1:])
c.DEFAULT_LOCK=lock
plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
now=[(plan.start+902)*10**9]
def producer(path,budget):
    path.mkdir()
    (path/"partial").write_bytes(b"synthetic partial")
    ready.write_text("READY",encoding="utf-8")
    while True:
        time.sleep(0.1)
with ResumableSyntheticCycle(root,plan,now=lambda:now[0]) as engine:
    now[0]=(plan.start+1802)*10**9
    engine.record_elapsed_missed()
    engine.step(usage=lambda root:SimpleNamespace(free=100*1024**3),
                synthetic_supervisor=producer)
"""

class ProcessInterruptionTests(unittest.TestCase):
    def test_killed_process_releases_locks_and_preserves_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            root=base/"dataset"
            lock=base/"pilot.lock"
            ready=base/"ready"
            plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
            j=Journal(root,plan)
            j.begin(0,(plan.start+2)*10**9)
            j.fail(0,"INTERRUPTED_UNVERIFIED")
            proc=subprocess.Popen([sys.executable,"-c",WORKER,str(root),str(lock),str(ready)],
                                  cwd=str(Path(__file__).resolve().parents[1]),
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                deadline=time.monotonic()+30
                while not ready.exists() and proc.poll() is None and time.monotonic()<deadline:
                    time.sleep(0.05)
                if not ready.exists():
                    if proc.poll() is None:
                        proc.kill()
                    out,err=proc.communicate(timeout=10)
                    self.fail("Worker did not reach RUNNING: "+repr((out,err)))
                for path in (lock,lock.with_name(".intravela_v2.supervisor.lock"),
                             root.with_name(root.name+".coordinator.lock")):
                    with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                        with CaptureLock(path):
                            pass
                self.assertEqual(Journal(root,plan).data["blocks"][-1]["state"],"RUNNING")
                proc.kill()
                proc.communicate(timeout=10)
                self.assertNotEqual(proc.returncode,0)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate(timeout=10)
            partial=root/"block_0002"/"partial"
            self.assertEqual(partial.read_bytes(),b"synthetic partial")
            now=(plan.end+2)*10**9
            with patch.object(persistence,"DEFAULT_LOCK",lock), patch.object(reconstruction,"DEFAULT_LOCK",lock), patch.object(coordinator,"DEFAULT_LOCK",lock):
                digest=hashlib.sha256((root/"progress.json").read_bytes()).hexdigest()
                persistence.persist(root,now_ns=now,expected_progress_sha256=digest)
                rebuilt=reconstruction.reconstruct(root,now_ns=now)
                self.assertEqual([b["state"] for b in rebuilt["blocks"]],
                                 ["FAILED","MISSED","FAILED","MISSED"])
                with coordinator.ResumableCoordinator(root,plan,now=lambda:now) as engine:
                    result=engine.finalize()
                self.assertEqual(result["status"],"OFFLINE_SPARSE_FINAL_VERIFIED")
                self.assertFalse(result["authorizes_collection"])
                self.assertTrue(result["evaluation_sealed"])
            self.assertEqual(partial.read_bytes(),b"synthetic partial")

if __name__=="__main__":
    unittest.main()
