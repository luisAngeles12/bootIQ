import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from ejecutar_piloto_protegido_offline_v2 import execute_offline

CHILD=r"""
import sys
from bloqueo_intravela_v2 import CaptureLock
with CaptureLock(sys.argv[1]):
    pass
"""

class GuardedWorkerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.now=(self.plan.start+2)*10**9
        self.j.begin(0,self.now)
        self.block=self.root/"block_0000"
        self.block.mkdir()
        self.digest=hashlib.sha256(self.j.path.read_bytes()).hexdigest()
        self.called=0

    def run_worker(self,worker):
        return execute_offline(self.root,index=0,expected_progress_sha256=self.digest,
                               synthetic_worker=worker,now=lambda:self.now,lock_path=self.lock)

    def worker(self,path):
        self.called+=1
        self.assertEqual(path,self.block.resolve())
        return "synthetic"

    def test_lock_held_through_worker(self):
        def worker(path):
            proc=subprocess.run([sys.executable,"-c",CHILD,str(self.lock)],
                                cwd=Path(__file__).resolve().parents[1],
                                capture_output=True,timeout=10)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn(b"CAPTURE_LOCK_UNAVAILABLE",proc.stderr)
            return self.worker(path)
        r=self.run_worker(worker)
        self.assertEqual(r["status"],"OFFLINE_GUARDED_WORKER_FINISHED")
        self.assertEqual(r["result"],"synthetic")
        self.assertFalse(r["authorizes_collection"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        with CaptureLock(self.lock):
            pass

    def test_late_worker_after_recovery_never_called(self):
        with CaptureLock(self.lock):
            self.j.recover()
        with self.assertRaisesRegex(ValueError,"ADMISSION_JOURNAL_CHANGED"):
            self.run_worker(self.worker)
        self.assertEqual(self.called,0)

    def test_worker_exception_releases_lock(self):
        def worker(path):
            raise RuntimeError("SYNTHETIC_FAILURE")
        with self.assertRaisesRegex(RuntimeError,"SYNTHETIC_FAILURE"):
            self.run_worker(worker)
        with CaptureLock(self.lock):
            pass

    def test_interrupt_releases_lock(self):
        def worker(path):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_worker(worker)
        with CaptureLock(self.lock):
            pass

    def test_missing_block_refused(self):
        self.block.rmdir()
        with self.assertRaisesRegex(ValueError,"EXPECTED_BLOCK_DIRECTORY"):
            self.run_worker(self.worker)
        self.assertEqual(self.called,0)

    def test_busy_lock_refused(self):
        with CaptureLock(self.lock):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                self.run_worker(self.worker)
        self.assertEqual(self.called,0)

    def test_late_admission_refused(self):
        self.now=(self.plan.start+21)*10**9
        with self.assertRaisesRegex(ValueError,"ADMISSION_WINDOW_EXPIRED"):
            self.run_worker(self.worker)
        self.assertEqual(self.called,0)

if __name__=="__main__":
    unittest.main()
