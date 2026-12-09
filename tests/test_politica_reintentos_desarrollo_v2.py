import unittest
from plan_captura_desarrollo_v2 import Plan
from politica_reintentos_desarrollo_v2 import next_decision, NS

class Tests(unittest.TestCase):
    def setUp(self):
        self.plan = Plan()
        self.start = self.plan.start * NS

    def record(self, i=1, start=0, end=100, outcome="RETRY_CONNECTION_LOST"):
        return dict(attempt=i, started_ns=self.start+start*NS,
                    ended_ns=self.start+end*NS, outcome=outcome)

    def decision(self, now, history=()):
        return next_decision(self.plan, 0, self.start+now*NS, history)

    def test_first(self):
        self.assertEqual(self.decision(0)["attempt"], 1)

    def test_backoff(self):
        r = self.decision(104, [self.record()])
        self.assertEqual(r["status"], "WAIT_OFFLINE_ONLY")
        self.assertEqual(r["earliest_ns"], self.start+105*NS)
        self.assertEqual(self.decision(105,[self.record()])["attempt"],2)

    def test_second_backoff(self):
        h = [self.record(),self.record(2,105,200)]
        self.assertEqual(self.decision(209,h)["status"],"WAIT_OFFLINE_ONLY")
        self.assertEqual(self.decision(210,h)["attempt"],3)

    def test_retry_limit(self):
        h = [self.record(),self.record(2,105,200),self.record(3,210,300)]
        self.assertEqual(self.decision(300,h)["status"],"RETRY_LIMIT")

    def test_non_retryable(self):
        for reason in ("STOP_TIMEOUT","STOP_UNVERIFIED","STOP_LOCK_PRESENT"):
            self.assertEqual(self.decision(100,[self.record(outcome=reason)])["status"],
                             "STOP_NON_RETRYABLE")

    def test_accepted(self):
        h = [self.record(outcome="ACCEPTED")]
        self.assertEqual(self.decision(100,h)["status"],"ALREADY_ACCEPTED")
        h.append(self.record(2,105,200))
        self.assertEqual(self.decision(200,h)["status"],"STOP_ATTEMPT_AFTER_ACCEPTANCE")

    def test_overlap(self):
        h = [self.record(),self.record(2,99,200)]
        self.assertEqual(self.decision(200,h)["status"],"STOP_OVERLAPPING_ATTEMPTS")

    def test_clock_reversed(self):
        self.assertEqual(self.decision(99,[self.record()])["status"],"STOP_CLOCK_REVERSED")

    def test_outside(self):
        self.assertEqual(self.decision(900,[self.record(end=900)])["status"],"STOP_OUTSIDE_BLOCK")
        self.assertEqual(self.decision(900)["status"],"OUTSIDE_BLOCK")

    def test_insufficient(self):
        self.assertEqual(self.decision(831,[self.record(end=826)])["status"],"INSUFFICIENT_TIME")

    def test_invalid_history(self):
        for h in ({},[self.record(2)],[self.record()]*4):
            with self.assertRaises(ValueError):
                self.decision(200,h)

if __name__ == "__main__":
    unittest.main()
