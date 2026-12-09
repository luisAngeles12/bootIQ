import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal

class Tests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.plan = Plan()
        self.ns = self.plan.start * 10**9
        self.j = Journal(self.root, self.plan)

    def evidence(self):
        return dict(first_receive_ns=self.ns, last_receive_ns=self.ns+1,
                    records=2, manifest_sha256="a"*64)

    def test_reopen_complete(self):
        self.j.begin(0, self.ns)
        self.j.complete(0, self.evidence())
        j = Journal(self.root, self.plan)
        self.assertEqual(j.data, self.j.data)
        with self.assertRaises(ValueError):
            j.begin(0, self.ns)

    def test_recovery_stops(self):
        self.j.begin(0, self.ns)
        j = Journal(self.root, self.plan)
        self.assertTrue(j.recover())
        self.assertEqual(j.data["blocks"][0]["state"], "FAILED")
        self.assertFalse(j.recover())
        with self.assertRaises(RuntimeError):
            j.begin(1, self.ns+900*10**9)

    def test_missed(self):
        with self.assertRaises(ValueError):
            self.j.miss(0, self.ns)
        self.j.miss(0, self.ns+900*10**9)
        self.j.begin(1, self.ns+900*10**9)
        self.assertEqual(self.j.data["blocks"][0]["state"], "MISSED")

    def test_invalid_evidence(self):
        self.j.begin(0, self.ns)
        for changes in (dict(last_receive_ns=self.ns+900*10**9),
                        dict(records=0), dict(manifest_sha256="bad")):
            with self.assertRaises(ValueError):
                self.j.complete(0, dict(self.evidence(), **changes))
        self.assertEqual(self.j.data["blocks"][0]["state"], "RUNNING")

    def test_plan_mismatch(self):
        with self.assertRaises(ValueError):
            Journal(self.root, replace(self.plan, max_attempts=2))

    def test_write_failure(self):
        with patch("registro_captura_desarrollo_v2.atomic_json",
                   side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.j.begin(0, self.ns)
        self.assertEqual(self.j.data["blocks"], [])
        self.assertEqual(Journal(self.root, self.plan).data["blocks"], [])

    def test_unresolved_temp(self):
        (self.root/"progress.tmp").touch()
        with self.assertRaises(RuntimeError):
            Journal(self.root, self.plan)

    def test_nonsequential(self):
        with self.assertRaises(ValueError):
            self.j.begin(1, self.ns+900*10**9)

if __name__ == "__main__":
    unittest.main()
