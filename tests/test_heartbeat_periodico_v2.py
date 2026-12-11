import json
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from heartbeat_diagnostico_v2 import Heartbeat
from heartbeat_periodico_v2 import PeriodicHeartbeat

class PeriodicTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"heartbeat.json"
        self.h=Heartbeat(self.path)

    def worker(self,heartbeat=None,interval=0.01):
        w=PeriodicHeartbeat(heartbeat or self.h,interval=interval)
        def cleanup():
            w._stop.set()
            if w._thread is not None:
                w._thread.join(3)
        self.addCleanup(cleanup)
        return w

    def test_periodic_persistence_and_terminal_state(self):
        seen=threading.Event()
        real=self.h.pulse
        def pulse(phase,*,index=None):
            data=real(phase,index=index)
            if data["sequence"]>=3:
                seen.set()
            return data
        self.h.pulse=pulse
        w=self.worker()
        w.start("CAPTURE",index=2)
        self.assertTrue(seen.wait(3))
        data=w.close("FINISHED")
        self.assertGreaterEqual(data["sequence"],4)
        self.assertEqual(data["index"],2)
        self.assertEqual(data["phase"],"FINISHED")
        self.assertFalse(w._thread.is_alive())
        self.assertEqual(json.loads(self.path.read_text()),data)
        self.assertFalse(data["authorizes_collection"])

    def test_phase_immediately_persisted(self):
        w=self.worker(interval=60)
        w.start()
        w.phase("VERIFYING",index=1)
        data=json.loads(self.path.read_text())
        self.assertEqual((data["phase"],data["index"],data["sequence"]),("VERIFYING",1,2))
        w.close()

    def test_worker_disk_failure_is_observable(self):
        attempted=threading.Event()
        real=self.h.pulse
        def pulse(phase,*,index=None):
            if self.h.sequence:
                attempted.set()
                raise OSError("disk error")
            return real(phase,index=index)
        self.h.pulse=pulse
        w=self.worker()
        w.start()
        self.assertTrue(attempted.wait(3))
        w._thread.join(3)
        self.assertFalse(w._thread.is_alive())
        with self.assertRaisesRegex(RuntimeError,"HEARTBEAT_WORKER_FAILED"):
            w.check()
        with self.assertRaisesRegex(RuntimeError,"HEARTBEAT_WORKER_FAILED"):
            w.close()
        self.assertEqual(json.loads(self.path.read_text())["sequence"],1)

    def test_join_timeout_does_not_publish_terminal_state(self):
        entered=threading.Event()
        release=threading.Event()
        real=self.h.pulse
        def pulse(phase,*,index=None):
            if self.h.sequence:
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("test release timeout")
            return real(phase,index=index)
        self.h.pulse=pulse
        w=self.worker()
        self.addCleanup(release.set)
        w.start()
        try:
            self.assertTrue(entered.wait(3))
            with self.assertRaisesRegex(RuntimeError,"HEARTBEAT_JOIN_TIMEOUT"):
                w.close(timeout=0.01)
            self.assertEqual(json.loads(self.path.read_text())["phase"],"WAITING")
        finally:
            release.set()
        w.close(timeout=3)

    def test_lifecycle(self):
        w=self.worker(interval=60)
        with self.assertRaisesRegex(RuntimeError,"HEARTBEAT_NOT_STARTED"):
            w.phase("CAPTURE")
        w.start()
        with self.assertRaisesRegex(RuntimeError,"HEARTBEAT_ALREADY_STARTED"):
            w.start()
        with self.assertRaisesRegex(ValueError,"TERMINAL_PHASE_REQUIRES_CLOSE"):
            w.phase("FINISHED")
        w.close()
        with self.assertRaisesRegex(RuntimeError,"HEARTBEAT_WORKER_CLOSED"):
            w.check()

    def test_invalid_interval(self):
        for value in (0,-1,True,float("nan"),float("inf"),"10"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError,"INVALID_HEARTBEAT_INTERVAL"):
                    PeriodicHeartbeat(self.h,interval=value)

    def test_invalid_terminal_phase(self):
        w=self.worker(interval=60)
        w.start()
        with self.assertRaisesRegex(ValueError,"INVALID_TERMINAL_PHASE"):
            w.close("CAPTURE")
        w.check()
        w.close()

if __name__=="__main__":
    unittest.main()
