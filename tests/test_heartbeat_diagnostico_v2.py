import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from heartbeat_diagnostico_v2 import Heartbeat

class HeartbeatTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"heartbeat.json"
        self.wall=1000000000
        self.mono=100
        self.h=Heartbeat(self.path,clock=lambda:self.wall,monotonic=lambda:self.mono)

    def read(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_persistence_and_sequence(self):
        a=self.h.pulse("WAITING",index=0)
        self.wall+=100
        self.mono+=100
        b=self.h.pulse("CAPTURE",index=0)
        self.assertEqual(self.read(),b)
        self.assertEqual(a["run_id"],b["run_id"])
        self.assertEqual(b["sequence"],2)
        self.assertGreater(b["monotonic_ns"],a["monotonic_ns"])
        self.assertEqual(b["status"],"INFORMATIONAL_ONLY")
        for key in ("authorizes_collection","authorizes_trades","authorizes_learning","coverage_certified"):
            self.assertIs(b[key],False)
        self.assertIs(b["evaluation_sealed"],True)

    def test_terminal_phases(self):
        for phase in ("FINISHED","STOPPED"):
            with self.subTest(phase=phase):
                path=self.path.with_name(phase+".json")
                h=Heartbeat(path)
                h.pulse(phase)
                with self.assertRaisesRegex(RuntimeError,"HEARTBEAT_CLOSED"):
                    h.pulse("CAPTURE")
                self.assertEqual(json.loads(path.read_text())["phase"],phase)

    def test_existing_file_refused(self):
        a=self.h.pulse("WAITING")
        with self.assertRaisesRegex(ValueError,"NEW_HEARTBEAT_REQUIRED"):
            Heartbeat(self.path)
        self.assertEqual(self.read(),a)

    def test_invalid_phase(self):
        with self.assertRaisesRegex(ValueError,"INVALID_HEARTBEAT_PHASE"):
            self.h.pulse("UNKNOWN")
        self.assertFalse(self.path.exists())

    def test_invalid_index(self):
        for index in (-1,True,1.5,"0"):
            with self.assertRaisesRegex(ValueError,"INVALID_HEARTBEAT_INDEX"):
                self.h.pulse("CAPTURE",index=index)
        self.assertFalse(self.path.exists())

    def test_clock_regression(self):
        a=self.h.pulse("WAITING")
        self.mono-=1
        with self.assertRaisesRegex(ValueError,"MONOTONIC_CLOCK_REGRESSION"):
            self.h.pulse("CAPTURE")
        self.assertEqual(self.read(),a)
        self.assertEqual(self.h.sequence,1)

    def test_wall_clock_adjustment_is_not_liveness(self):
        a=self.h.pulse("WAITING")
        self.wall-=100
        self.mono+=100
        b=self.h.pulse("CAPTURE")
        self.assertLess(b["wall_ns"],a["wall_ns"])
        self.assertEqual(b["status"],"INFORMATIONAL_ONLY")

    def test_write_failure_keeps_previous_pulse(self):
        a=self.h.pulse("WAITING")
        with patch("heartbeat_diagnostico_v2.atomic_json",side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                self.h.pulse("FINISHED")
        self.assertEqual(self.read(),a)
        self.assertEqual(self.h.sequence,1)
        self.assertFalse(self.h.closed)

if __name__=="__main__":
    unittest.main()
