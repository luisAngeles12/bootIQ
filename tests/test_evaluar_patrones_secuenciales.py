import json
import unittest
import evaluar_patrones_secuenciales as m
from motor_causal_prospectivo import Candle


class PatternEvaluationTests(unittest.TestCase):
    def row(self,t=0,a="A",outcome="CALL",p=None,recent=1):
        return dict(asset=a,signal_ts=t,maturity_ts=t+60,outcome=outcome,
                    recent_direction=recent,patterns={"REJECTION_CONFIRM":"CALL"} if p is None else p)

    def test_cohorts(self):
        self.assertEqual(len(set(m.COHORTS)),14)
        self.assertEqual(len(m.REFERENCES),6)

    def test_direction_filter(self):
        r=self.row()
        self.assertEqual(m.direction(r,"REJECTION_CONFIRM:CALL"),"CALL")
        self.assertIsNone(m.direction(r,"REJECTION_CONFIRM:PUT"))

    def test_follow_inverse(self):
        s=m.summarize([self.row(),self.row(60,outcome="PUT")])["REJECTION_CONFIRM"]["models"]
        self.assertEqual(s["FOLLOW"]["wins"],1)
        self.assertEqual(s["INVERSE"]["wins"],1)
        self.assertEqual(s["FOLLOW"]["pnl83"],-.17)

    def test_nonbinary(self):
        s=m.stats([("CALL","FLAT"),("PUT","MISSING"),(None,"CALL")],5)
        self.assertEqual((s["flat"],s["missing"],s["skipped"],s["selected"]),(1,1,1,2))
        self.assertEqual(s["coverage"],.4)
        self.assertIsNone(s["winrate"])

    def test_payout(self):
        s=m.stats([("CALL","CALL"),("PUT","PUT"),("PUT","CALL")],3)
        self.assertEqual(s["pnl83"],.66)
        self.assertEqual(s["pnl75"],.5)

    def test_flat_recent(self):
        s=m.summarize([self.row(recent=0)])["ANY"]["models"]
        self.assertEqual(s["PERSISTENCE"]["selected"],0)
        self.assertEqual(s["REVERSAL"]["skipped"],1)
        self.assertEqual(s["FOLLOW"]["selected"],1)

    def test_union_no_double_count(self):
        r=self.row(p={"REJECTION_CONFIRM":"CALL","BREAKOUT_CONFIRM":"CALL"})
        s=m.summarize([r])
        self.assertEqual(s["ANY"]["opportunities"],1)
        self.assertEqual(s["MULTIPLE"]["opportunities"],1)

    def test_conflict(self):
        r=self.row(p={"REJECTION_CONFIRM":"CALL","BREAKOUT_CONFIRM":"PUT"})
        s=m.audit([r])
        self.assertEqual(s["conflicts"],1)
        self.assertEqual(s["all_assets"]["overall"]["ANY"]["opportunities"],0)
        self.assertEqual(s["all_assets"]["overall"]["REJECTION_CONFIRM"]["opportunities"],1)

    def test_select_before_filter(self):
        s=m.audit([self.row(a="A",p={}),self.row(a="B")])
        self.assertEqual(s["selectors"]["S0"]["overall"]["ANY"]["opportunities"],0)
        self.assertEqual(s["selectors"]["S1"]["overall"]["ANY"]["opportunities"],1)

    def test_missing_not_replaced(self):
        s=m.audit([self.row(a="A",outcome="MISSING"),self.row(a="B")])
        self.assertEqual(s["selectors"]["S0"]["overall"]["ANY"]["models"]["FOLLOW"]["missing"],1)

    def test_empty(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_PATTERN_UNIVERSE"):
            m.audit([])

    def test_invalid_row(self):
        for r in (self.row(outcome="OTHER"),self.row(p={"UNKNOWN":"CALL"}),
                  self.row(recent=2),dict(self.row(),maturity_ts=120)):
            with self.assertRaisesRegex(ValueError,"INVALID_PATTERN_ROW"):
                m.audit([r])

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SELECTOR_ID"):
            m.audit([self.row(),self.row()])

    def test_reconcile(self):
        candles=tuple(Candle("A",i*60,10,10,11,9,1) for i in range(31))
        r=m.reconcile(candles,start=0,end=1920)
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]["outcome"],"FLAT")
        self.assertEqual(r[0]["signal_ts"],1800)
        self.assertEqual(r[0]["maturity_ts"],1860)

    def test_reconcile_missing(self):
        candles=tuple(Candle("A",i*60,10,10,11,9,1) for i in range(30))
        r=m.reconcile(candles,start=0,end=1920)
        self.assertEqual(r[0]["outcome"],"MISSING")

    def test_groups_and_flags(self):
        r=m.audit([self.row(),self.row(86400,a="B")])
        self.assertEqual(len(r["all_assets"]["by_day"]),2)
        self.assertEqual(len(r["all_assets"]["by_asset"]),2)
        self.assertEqual(set(r["selectors"]),set(m.SELECTORS))
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
