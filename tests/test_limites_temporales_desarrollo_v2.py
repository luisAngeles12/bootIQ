import unittest
from plan_captura_desarrollo_v2 import Plan
from limites_temporales_desarrollo_v2 import attempt_budget, elapsed_within, NS

class Tests(unittest.TestCase):
    def setUp(self):
        self.plan = Plan()
        self.start = self.plan.start * NS

    def budget(self, elapsed, **kwargs):
        return attempt_budget(self.plan, 0, self.start + elapsed,
                              **dict({"attempt": 1}, **kwargs))

    def test_initial_budget(self):
        self.assertEqual(self.budget(0)["seconds"], 840)

    def test_remaining_budget(self):
        for elapsed, seconds in ((300,540),(600,240),(830,10)):
            self.assertEqual(self.budget(elapsed*NS)["seconds"], seconds)

    def test_fractional_second(self):
        self.assertEqual(self.budget(830*NS+1)["status"], "INSUFFICIENT_TIME")

    def test_outside_block(self):
        for elapsed in (-1,900*NS):
            self.assertEqual(self.budget(elapsed)["status"], "OUTSIDE_BLOCK")

    def test_attempt_limit(self):
        for attempt in (0,4,True,1.5):
            with self.assertRaises(ValueError):
                self.budget(0,attempt=attempt)
        self.assertEqual(self.budget(300*NS,attempt=3)["seconds"],540)

    def test_invalid_reserve(self):
        for reserve in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                self.budget(0,reserve_seconds=reserve)

    def test_observed_interval(self):
        self.assertTrue(elapsed_within(self.plan,0,self.start,self.start+900*NS-1))
        self.assertFalse(elapsed_within(self.plan,0,self.start,self.start+900*NS))
        self.assertFalse(elapsed_within(self.plan,0,self.start-1,self.start))

    def test_reversed_clock(self):
        with self.assertRaisesRegex(ValueError,"CLOCK_REVERSED"):
            elapsed_within(self.plan,0,self.start+1,self.start)

if __name__ == "__main__":
    unittest.main()
