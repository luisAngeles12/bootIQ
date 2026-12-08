import unittest
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from unittest.mock import patch
import evaluar_validacion_independiente as e


class StatisticalKernelTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 12, 9, tzinfo=timezone.utc)
        self.days = [(self.start + timedelta(days=i)).date().isoformat()
                     for i in range(20)]

    def rows(self, days=20, wins=8, losses=2):
        result = []
        for d in range(days):
            for i in range(wins+losses):
                t = int((self.start+timedelta(days=d,minutes=2*i)).timestamp())
                result.append({"id":f"{d}:{i}", "asset":"EURUSD-OTC",
                               "signal_ts":t, "maturity_ts":t+60,
                               "result":"WIN" if i<wins else "LOSS"})
        return result

    def test_exact_pnl(self):
        self.assertEqual(e.pnl(120,80),Fraction(98,5))
        self.assertEqual(e.pnl(120,80,e.STRESS),Fraction(10))

    def test_wilson_reference(self):
        self.assertAlmostEqual(e.wilson_lower(120,200),0.5418,places=3)
        self.assertLess(e.wilson_lower(120,200),float(1/(1+e.PAYOUT)))

    def test_invalid_counts(self):
        for w,n in ((3,2),(-1,2),(0,-1),(1.0,2)):
            with self.subTest(w=w,n=n), self.assertRaises(ValueError):
                e.wilson_lower(w,n)

    def test_empty(self):
        m=e.metrics([],0,self.days)
        self.assertIsNone(m["overall"]["winrate"])
        self.assertIsNone(m["bootstrap_lower_95"])
        self.assertIsNone(m["coverage"])
        self.assertFalse(m["partial_gates"]["sample"])

    def test_small_perfect_sample(self):
        m=e.metrics(self.rows(days=2,wins=10,losses=0),20,self.days)
        self.assertEqual(m["overall"]["winrate"],1)
        self.assertFalse(m["partial_gates"]["sample"])
        self.assertFalse(m["partial_gates"]["active_days"])

    def test_sixty_percent_is_not_enough(self):
        m=e.metrics(self.rows(wins=6,losses=4),200,self.days)
        self.assertTrue(m["partial_gates"]["winrate"])
        self.assertFalse(m["partial_gates"]["wilson"])

    def test_negative_pnl(self):
        m=e.metrics(self.rows(wins=5,losses=5),200,self.days)
        self.assertFalse(m["partial_gates"]["pnl_83"])
        self.assertFalse(m["partial_gates"]["pnl_75"])

    def test_concentrated_profit(self):
        rows=self.rows(wins=10,losses=0)
        for r in rows:
            if int(r["id"].split(":")[0])>=8:
                r["result"]="LOSS"
        m=e.metrics(rows,200,self.days)
        self.assertEqual(m["positive_active_days"],8)
        self.assertFalse(m["partial_gates"]["positive_days"])
        self.assertLess(m["bootstrap_lower_95"],0)

    def test_duplicate_id(self):
        rows=self.rows()
        rows[1]["id"]=rows[0]["id"]
        with self.assertRaisesRegex(ValueError,"INVALID_ID"):
            e.metrics(rows,200,self.days)

    def test_overlap_across_assets(self):
        rows=self.rows()
        rows[1]["signal_ts"]=rows[0]["signal_ts"]+30
        rows[1]["asset"]="GBPUSD-OTC"
        with self.assertRaisesRegex(ValueError,"OVERLAPPING"):
            e.metrics(rows,200,self.days)

    def test_invalid_maturity(self):
        rows=self.rows()
        rows[0]["maturity_ts"]=rows[0]["signal_ts"]
        with self.assertRaisesRegex(ValueError,"INVALID_INTERVAL"):
            e.metrics(rows,200,self.days)

    def test_discontinuous_calendar(self):
        with self.assertRaisesRegex(ValueError,"NONCONTIGUOUS"):
            e.metrics([],0,self.days[:1]+self.days[2:])

    def test_outside_calendar(self):
        rows=self.rows(days=1)
        with self.assertRaisesRegex(ValueError,"OUTSIDE_CALENDAR"):
            e.metrics(rows,len(rows),self.days[1:])

    def test_bad_denominator(self):
        with self.assertRaisesRegex(ValueError,"INVALID_DENOMINATOR"):
            e.metrics(self.rows(),199,self.days)

    def test_bootstrap_reproducible(self):
        days=[(8,2),(6,4),(0,0),(2,8)]
        self.assertEqual(e.bootstrap_lower(days),e.bootstrap_lower(days))

    def test_constant_day_bootstrap(self):
        self.assertAlmostEqual(e.bootstrap_lower([(8,2)]*20),0.464)

    def test_unsupported_outcome(self):
        rows=self.rows()
        rows[0]["result"]="DRAW"
        with self.assertRaisesRegex(ValueError,"UNSUPPORTED_OUTCOME"):
            e.metrics(rows,200,self.days)

    def test_low_coverage(self):
        m=e.metrics(self.rows(),4001,self.days)
        self.assertFalse(m["partial_gates"]["coverage"])

    def test_all_partial_gates_never_authorize(self):
        m=e.metrics(self.rows(),200,self.days)
        self.assertTrue(all(m["partial_gates"].values()))
        self.assertEqual(m["status"],"DESCRIPTIVE_ONLY")
        self.assertFalse(m["authorizes_trades"])
        self.assertFalse(m["authorizes_learning"])
        self.assertEqual(len(m["blocks_20"]),10)
        self.assertEqual(sum(x["n"] for x in m["daily"].values()),200)
        self.assertEqual(sum(x["n"] for x in m["assets"].values()),200)


if __name__=="__main__":
    unittest.main()
