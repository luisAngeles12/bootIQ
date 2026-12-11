"""Independent OS processes; no broker, no credentials."""
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from contextlib import ExitStack
from bloqueo_intravela_v2 import CaptureLock

CHILD = r"""
import sys,time
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
lock,ready,stop=map(Path,sys.argv[1:])
with CaptureLock(lock):
    ready.write_text("READY",encoding="utf-8")
    while not stop.exists():
        time.sleep(0.02)
"""
PARENT = r"""
import sys,time,subprocess
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
supervisor,pilot,dataset,ready,stop=map(Path,sys.argv[1:6])
with CaptureLock(supervisor), CaptureLock(dataset):
    with CaptureLock(pilot):
        pass
    proc=subprocess.Popen([sys.executable,"-c",sys.argv[6],str(pilot),str(ready),str(stop)],
                          stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        time.sleep(0.02)
"""
class LockHandoffTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.pilot=self.base/"pilot.lock"
        self.supervisor=self.base/"supervisor.lock"
        self.dataset=self.base/"dataset.lock"
        self.ready=self.base/"ready"
        self.stop=self.base/"stop"
        self.cwd=str(Path(__file__).resolve().parents[1])

    def test_parent_pilot_lock_conflict(self):
        with CaptureLock(self.pilot):
            proc=subprocess.run([sys.executable,"-c",CHILD,str(self.pilot),str(self.ready),str(self.stop)],
                                cwd=self.cwd,capture_output=True,timeout=10)
        self.assertNotEqual(proc.returncode,0)
        self.assertIn(b"CAPTURE_LOCK_UNAVAILABLE",proc.stderr)
        self.assertFalse(self.ready.exists())

    def test_orphan_pilot_blocks_recovery(self):
        proc=subprocess.Popen([sys.executable,"-c",PARENT,str(self.supervisor),str(self.pilot),
                               str(self.dataset),str(self.ready),str(self.stop),CHILD],cwd=self.cwd,
                              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+20
            while not self.ready.exists() and proc.poll() is None and time.monotonic()<deadline:
                time.sleep(0.05)
            self.assertTrue(self.ready.exists(),f"child failed to acquire pilot lock; parent returncode={proc.poll()}")
            for lock in (self.supervisor,self.dataset,self.pilot):
                with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                    with CaptureLock(lock):
                        pass
            proc.kill()
            proc.wait(timeout=10)
            with CaptureLock(self.supervisor), CaptureLock(self.dataset):
                with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                    with CaptureLock(self.pilot):
                        pass
        finally:
            self.stop.touch()
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            deadline=time.monotonic()+10
            while True:
                try:
                    with ExitStack() as stack:
                        for lock in (self.supervisor,self.pilot,self.dataset):
                            stack.enter_context(CaptureLock(lock))
                    break
                except RuntimeError as exc:
                    if "CAPTURE_LOCK_UNAVAILABLE" not in str(exc) or time.monotonic()>=deadline:
                        raise
                    time.sleep(0.05)

if __name__=="__main__":
    unittest.main()
