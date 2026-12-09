import json
import unittest
import evaluar_patrones_contextuales as m
from motor_causal_prospectivo import Candle


class ContextTests(unittest.TestCase):
    def row(self,t=0,a="A",present=True,outcome="CALL",recent=1,regime="LATERAL:NORMAL"):
        return dict(asset=a,signal_ts=t,outcome=outcome,recent_direction=recent,
                    regime=regime,patterns={"REJECTION_CONFIRM":"CALL"} if present else {})

    def compare(self,rows):
        return m.compare(rows,"REJECTION_CONFIRM",len(rows))

    def test_schema(self):
        self.assertEqual(len(set(m.REGIMES)),12)
        self.assertEqual(len(m.PATTERNS),4)

    def test_partition(self):
        s=self.compare([self.row(),self.row(60,present=False)])
        self.assertEqual((s["present"],s["absent"]),(1,1))

    def test_matched_delta(self):
        s=self.compare([self.row(),self.row(60,present=False,outcome="PUT")])["models"]
        self.assertEqual(s["PERSISTENCE"]["standardized_delta"],1.)
        self.assertEqual(s["REVERSAL"]["standardized_delta"],-1.)
        self.assertEqual(s["PERSISTENCE"]["matched_binary"],1)

    def test_asset_control(self):
        s=self.compare([self.row(),self.row(60,a="B",present=False)])["models"]["PERSISTENCE"]
        self.assertEqual(s["unmatched_present_binary"],1)
        self.assertIsNone(s["standardized_delta"])

    def test_day_control(self):
        s=self.compare([self.row(),self.row(86400,present=False)])["models"]["PERSISTENCE"]
        self.assertEqual(s["matched_binary"],0)

    def test_direction_control(self):
        s=self.compare([self.row(),self.row(60,present=False,recent=-1)])["models"]["PERSISTENCE"]
        self.assertEqual(s["matched_binary"],0)

    def test_weighted_strata(self):
        rows=[self.row(0),self.row(60),self.row(120,present=False,outcome="PUT"),
              self.row(0,a="B",outcome="PUT"),self.row(60,a="B",present=False)]
        s=self.compare(rows)["models"]["PERSISTENCE"]
        self.assertEqual(s["matched_binary"],3)
        self.assertEqual(s["matched_strata"],2)
        self.assertAlmostEqual(s["standardized_present_wr"],2/3)
        self.assertAlmostEqual(s["standardized_control_wr"],1/3)
        self.assertAlmostEqual(s["standardized_delta"],1/3)

    def test_nonbinary(self):
        rows=[self.row(outcome="FLAT"),self.row(60,outcome="MISSING"),
              self.row(120,present=False)]
        s=self.compare(rows)["models"]["PERSISTENCE"]
        self.assertEqual((s["present"]["flat"],s["present"]["missing"]),(1,1))
        self.assertEqual(s["matched_binary"],0)

    def test_zero_direction(self):
        s=self.compare([self.row(recent=0)])
        self.assertEqual(s["direction_mismatches"],1)
        self.assertEqual(s["models"]["PERSISTENCE"]["present"]["skipped"],1)

    def test_direction_mismatch(self):
        self.assertEqual(self.compare([self.row(recent=-1)])["direction_mismatches"],1)

    def test_regime_separation(self):
        r=m.audit([self.row(),self.row(60,present=False,regime="TREND_UP:NORMAL")])
        s=r["all_assets"]["regimes"]["LATERAL:NORMAL"]["patterns"]["REJECTION_CONFIRM"]
        self.assertEqual(s["absent"],0)
        self.assertEqual(s["models"]["PERSISTENCE"]["matched_binary"],0)

    def test_selector_before_pattern(self):
        r=m.audit([self.row(a="A",present=False),self.row(a="B")])
        for key,n in (("S0",0),("S1",1)):
            self.assertEqual(r["selectors"][key]["regimes"]["LATERAL:NORMAL"]["patterns"]["REJECTION_CONFIRM"]["present"],n)

    def test_denominator(self):
        r=m.audit([self.row(),self.row(60,regime="TREND_UP:NORMAL")])
        s=r["all_assets"]["regimes"]["LATERAL:NORMAL"]["patterns"]["REJECTION_CONFIRM"]["models"]["PERSISTENCE"]
        self.assertEqual(s["present"]["coverage"],.5)
        self.assertAlmostEqual(s["pnl83_per_universe"],.415)

    def test_empty_regimes_retained(self):
        r=m.audit([self.row()])
        self.assertEqual(len(r["all_assets"]["regimes"]),12)
        self.assertEqual(r["all_assets"]["regimes"]["TREND_DOWN:EXPANSION"]["opportunities"],0)

    def test_invalid(self):
        for r in (self.row(outcome="UNKNOWN"),self.row(recent=2),self.row(regime="UNKNOWN")):
            with self.assertRaisesRegex(ValueError,"INVALID_CONTEXT_ROW"):
                m.audit([r])

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SELECTOR_ID"):
            m.audit([self.row(),self.row()])

    def test_empty(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_CONTEXT_UNIVERSE"):
            m.audit([])

    def test_reconcile_warmup(self):
        candles=tuple(Candle("A",i*60,10,10,11,9,1) for i in range(151))
        rows,total=m.reconcile(candles,start=0,end=9120)
        self.assertEqual(total,121)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["signal_ts"],9000)
        self.assertEqual(rows[0]["outcome"],"FLAT")

    def test_flags(self):
        r=m.audit([self.row()])
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
