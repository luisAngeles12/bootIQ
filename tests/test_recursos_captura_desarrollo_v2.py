import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from plan_captura_desarrollo_v2 import Plan
from recursos_captura_desarrollo_v2 import inventory, preflight

class Tests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.plan = Plan()
        self.required = self.plan.max_attempts * self.plan.max_session_bytes + 2*1024*1024

    def test_empty(self):
        self.assertEqual(inventory(self.root), dict(files=0, stored_bytes=0))

    def test_counts_failed_and_partial(self):
        p = self.root / "failed"
        p.mkdir()
        (p / "segment.part").write_bytes(b"abc")
        (self.root / "progress.json").write_bytes(b"12345")
        self.assertEqual(inventory(self.root), dict(files=2, stored_bytes=8))

    def test_exact_free_boundary(self):
        r = preflight(self.root, self.plan,
                      usage=lambda p: SimpleNamespace(free=self.plan.min_free_bytes+self.required))
        self.assertEqual(r["required_bytes"], self.required)

    def test_free_limit(self):
        with self.assertRaisesRegex(RuntimeError, "FREE_DISK_RESERVE"):
            preflight(self.root, self.plan,
                      usage=lambda p: SimpleNamespace(free=self.plan.min_free_bytes+self.required-1))

    def test_total_limit(self):
        from dataclasses import replace
        plan = replace(self.plan, max_total_bytes=self.required)
        (self.root / "failed.part").write_bytes(b"x")
        with self.assertRaisesRegex(RuntimeError, "TOTAL_DISK_BUDGET"):
            preflight(self.root, plan,
                      usage=lambda p: SimpleNamespace(free=plan.min_free_bytes+self.required))

    def test_invalid_free_space(self):
        for free in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                preflight(self.root, self.plan, usage=lambda p: SimpleNamespace(free=free))

    def test_missing_root(self):
        with self.assertRaises(ValueError):
            inventory(self.root / "missing")

    def test_link(self):
        target = self.root / "target"
        target.write_bytes(b"x")
        try:
            (self.root / "link").symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlink unavailable")
        with self.assertRaisesRegex(ValueError, "LINK_IN_DATASET"):
            inventory(self.root)

if __name__ == "__main__":
    unittest.main()
