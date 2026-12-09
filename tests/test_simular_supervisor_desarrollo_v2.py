import unittest
from plan_captura_desarrollo_v2 import Plan
from simular_supervisor_desarrollo_v2 import simulate
from limites_temporales_desarrollo_v2 import NS

class Tests(unittest.TestCase):
    def setUp(self):
        self.plan=Plan()
        self.start=self.plan.start*NS

    def test_accept_after_retry(self):
        r=simulate(self.plan,0,self.start,[(20,"RETRY_CONNECTION_LOST"),(30,"ACCEPTED")])
        self.assertEqual(r["status"],"ALREADY_ACCEPTED")
        self.assertEqual(len(r["history"]),2)
        self.assertEqual(r["history"][1]["started_ns"],self.start+25*NS)

    def test_deadline(self):
        r=simulate(self.plan,0,self.start,[(900,"ACCEPTED")])
        self.assertEqual(r["status"],"STOP_SIMULATED_DEADLINE")

    def test_reserve_exceeded(self):
        r=simulate(self.plan,0,self.start,[(841,"ACCEPTED")])
        self.assertEqual(r["status"],"STOP_SIMULATED_RESERVE")
        self.assertEqual(r["now_ns"],self.start+840*NS)
        self.assertEqual(r["history"],[])

    def test_exact_budget(self):
        r=simulate(self.plan,0,self.start,[(840,"ACCEPTED")])
        self.assertEqual(r["status"],"ALREADY_ACCEPTED")
        self.assertEqual(r["now_ns"],self.start+840*NS)

    def test_retry_limit(self):
        r=simulate(self.plan,0,self.start,[(20,"RETRY_CONNECTION_LOST")]*3)
        self.assertEqual(r["status"],"RETRY_LIMIT")

    def test_fatal(self):
        r=simulate(self.plan,0,self.start,[(20,"STOP_UNVERIFIED"),(30,"ACCEPTED")])
        self.assertEqual(r["status"],"STOP_NON_RETRYABLE")
        self.assertEqual(len(r["history"]),1)

    def test_insufficient_time(self):
        r=simulate(self.plan,0,self.start+850*NS,[(10,"ACCEPTED")])
        self.assertEqual(r["status"],"INSUFFICIENT_TIME")
        self.assertEqual(r["history"],[])

if __name__=="__main__":
    unittest.main()
