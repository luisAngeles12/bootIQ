import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path=Path(t.name)/"capture.lock"
        self.meta=self.path.with_name("capture.lock.owner.json")

    def test_owner_and_release(self):
        with CaptureLock(self.path) as lock:
            self.assertEqual(json.loads(self.meta.read_text())["token"],lock.owner["token"])
        self.assertEqual(json.loads(self.meta.read_text())["state"],"RELEASED")
        self.assertTrue(self.path.exists())

    def test_second_process_blocked(self):
        code="import sys; from bloqueo_intravela_v2 import CaptureLock; CaptureLock(sys.argv[1]).__enter__()"
        with CaptureLock(self.path):
            p=subprocess.run([sys.executable,"-c",code,str(self.path)],capture_output=True,timeout=15)
            self.assertNotEqual(p.returncode,0)
            self.assertIn(b"CAPTURE_LOCK_UNAVAILABLE",p.stderr)

    def test_process_exit_recovery(self):
        code="import os,sys; from bloqueo_intravela_v2 import CaptureLock; lock=CaptureLock(sys.argv[1]); lock.__enter__(); os._exit(0)"
        subprocess.run([sys.executable,"-c",code,str(self.path)],check=True,timeout=15)
        old=json.loads(self.meta.read_text())
        self.assertEqual(old["state"],"HELD")
        with CaptureLock(self.path) as lock:
            self.assertNotEqual(old["token"],lock.owner["token"])
            events=list(self.path.parent.glob("capture.lock.recovered.*.json"))
            self.assertEqual(len(events),1)
            self.assertEqual(json.loads(events[0].read_text())["previous"],old)

    def test_bad_metadata_blocks(self):
        self.meta.write_text('{"state":"UNKNOWN"}')
        with self.assertRaisesRegex(RuntimeError,"UNKNOWN_LOCK_METADATA"):
            with CaptureLock(self.path):
                self.fail("unexpected lock")
        self.assertEqual(json.loads(self.meta.read_text())["state"],"UNKNOWN")

    def test_distinct_scopes(self):
        with CaptureLock(self.path):
            with CaptureLock(self.path.with_name("other.lock")):
                pass

    def test_exception_release(self):
        with self.assertRaisesRegex(ValueError,"test"):
            with CaptureLock(self.path):
                raise ValueError("test")
        with CaptureLock(self.path):
            pass

    def test_changed_token(self):
        with self.assertRaisesRegex(RuntimeError,"LOCK_OWNER_CHANGED"):
            with CaptureLock(self.path):
                m=json.loads(self.meta.read_text())
                m["token"]="other"
                self.meta.write_text(json.dumps(m))
        self.assertEqual(json.loads(self.meta.read_text())["token"],"other")
