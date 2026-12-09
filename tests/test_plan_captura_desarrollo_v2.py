import unittest
from dataclasses import replace
from datetime import datetime, timezone
from plan_captura_desarrollo_v2 import Plan, START, END
from recursos_disco_intravela_v2 import GIB, MIB

class Tests(unittest.TestCase):
    def setUp(self):
        self.p = Plan()

    def test_calendar(self):
        self.assertEqual(datetime.fromtimestamp(START, timezone.utc).isoformat(),
                         "2026-12-10T00:00:00+00:00")
        self.assertEqual(datetime.fromtimestamp(END, timezone.utc).isoformat(),
                         "2026-12-30T00:00:00+00:00")
        self.assertEqual(self.p.count, 1920)

    def test_bounds(self):
        self.assertEqual(self.p.bounds(0), (START, START + 900))
        self.assertEqual(self.p.bounds(1919), (END - 900, END))
        for i in (-1, 1920, True, 1.5):
            with self.assertRaises(ValueError):
                self.p.bounds(i)

    def test_position(self):
        ns = 10**9
        for t, expected in (
            (START*ns-1, ("BEFORE", None)),
            (START*ns, ("WITHIN", 0)),
            ((START+900)*ns-1, ("WITHIN", 0)),
            ((START+900)*ns, ("WITHIN", 1)),
            (END*ns-1, ("WITHIN", 1919)),
            (END*ns, ("AFTER", None)),
        ):
            self.assertEqual(self.p.position(t), expected)

    def test_receipt_boundaries(self):
        ns = 10**9
        self.assertFalse(self.p.receipt_in_block(0, START*ns-1))
        self.assertTrue(self.p.receipt_in_block(0, START*ns))
        self.assertTrue(self.p.receipt_in_block(0, (START+900)*ns-1))
        self.assertFalse(self.p.receipt_in_block(0, (START+900)*ns))

    def test_invalid_plan(self):
        for kwargs in ({"block_seconds": 901}, {"block_seconds": 0},
                       {"end": START}, {"end": END+1},
                       {"max_attempts": 4}, {"max_attempts": True},
                       {"max_total_bytes": MIB}, {"min_free_bytes": -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                replace(self.p, **kwargs)

    def test_budget_boundary(self):
        self.p.check_budget(8*GIB-128*MIB, 2*GIB+128*MIB)
        with self.assertRaisesRegex(RuntimeError, "TOTAL_DISK_BUDGET"):
            self.p.check_budget(8*GIB-128*MIB+1, 3*GIB)
        with self.assertRaisesRegex(RuntimeError, "FREE_DISK_RESERVE"):
            self.p.check_budget(0, 2*GIB+128*MIB-1)

    def test_invalid_accounting_and_clock(self):
        for value in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                self.p.check_budget(value, 3*GIB)
            with self.assertRaises(ValueError):
                self.p.position(value)
            with self.assertRaises(ValueError):
                self.p.receipt_in_block(0, value)

if __name__ == "__main__":
    unittest.main()
