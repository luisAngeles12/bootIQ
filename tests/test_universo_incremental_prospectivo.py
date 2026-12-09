import unittest
import json
from unittest.mock import patch
from motor_causal_prospectivo import Candle
from variables_prospectivas import ALL_FEATURE_NAMES
import universo_incremental_prospectivo as m


class IncrementalUniverseTests(unittest.TestCase):
    def candles(self,n=151):
        return tuple(Candle("A",i*60,10,10,11,9,1) for i in range(n))

    def row(self,t=60,outcome="CALL",asset="A"):
        return dict(asset=asset,signal_ts=t,maturity_ts=t+60,outcome=outcome,
                    features={k:0. for k in ALL_FEATURE_NAMES},
                    context=dict(trend="LATERAL",volatility="NORMAL"),patterns={})

    def test_real_reconciliation(self):
        rows,total=m.build(self.candles(),start=0,end=9120)
        self.assertEqual(total,121)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["signal_ts"],9000)
        self.assertEqual(rows[0]["outcome"],"FLAT")
        self.assertEqual(rows[0]["context"],dict(trend="LATERAL",volatility="NORMAL"))

    def test_mismatched_keys(self):
        with patch.object(m,"patterns",return_value=[]):
            with self.assertRaisesRegex(ValueError,"INCREMENTAL_COHORT_MISMATCH"):
                m.build(self.candles(),start=0,end=9120)

    def test_duplicate_context(self):
        g=dict(asset="A",signal_ts=9000,trend="LATERAL",volatility="NORMAL")
        with patch.object(m,"assign",return_value=[g,g]):
            with self.assertRaisesRegex(ValueError,"INVALID_CONTEXT_KEYS"):
                m.build(self.candles(),start=0,end=9120)

    def test_unknown_context(self):
        g=dict(asset="B",signal_ts=9000,trend="LATERAL",volatility="NORMAL")
        with patch.object(m,"assign",return_value=[g]):
            with self.assertRaisesRegex(ValueError,"INVALID_CONTEXT_KEYS"):
                m.build(self.candles(),start=0,end=9120)

    def test_invalid_context(self):
        g=dict(asset="A",signal_ts=9000,trend="UNKNOWN",volatility="NORMAL")
        with patch.object(m,"assign",return_value=[g]):
            with self.assertRaisesRegex(ValueError,"INVALID_CONTEXT"):
                m.build(self.candles(),start=0,end=9120)

    def test_view_excludes_labels(self):
        r=self.row()
        v=m.view(r)
        self.assertEqual(set(v),{"asset","signal_ts","features","context","patterns"})
        self.assertNotIn("outcome",v)
        self.assertNotIn("maturity_ts",v)

    def test_view_copies_data(self):
        r=self.row()
        v=m.view(r)
        v["context"]["trend"]="OTHER"
        v["features"][ALL_FEATURE_NAMES[0]]=99
        v["patterns"]["REJECTION_CONFIRM"]="CALL"
        self.assertEqual(r["context"]["trend"],"LATERAL")
        self.assertEqual(r["features"][ALL_FEATURE_NAMES[0]],0)
        self.assertEqual(r["patterns"],{})

    def test_strict_maturity(self):
        rows=[self.row(60,"PUT"),self.row(86340),self.row(86400)]
        f=m.windows(rows,start=0,end=172800)[0]
        self.assertEqual(len(f["training"]),1)
        self.assertEqual(f["training"][0]["signal_ts"],60)
        self.assertEqual(len(f["prediction"]),1)
        self.assertNotIn("outcome",f["prediction"][0])

    def test_nonbinary_training_excluded(self):
        rows=[self.row(60,"FLAT"),self.row(120,"MISSING"),self.row(180,"PUT"),self.row(86400)]
        f=m.windows(rows,start=0,end=172800)[0]
        self.assertEqual(len(f["training"]),1)

    def test_empty_training_retained(self):
        f=m.windows([self.row(86400)],start=0,end=172800)[0]
        self.assertEqual(f["training"],())
        self.assertEqual(len(f["prediction"]),1)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError,"INVALID_ROW_ID"):
            m.windows([self.row(),self.row()],start=0,end=172800)

    def test_audit_flags_and_counts(self):
        r=m.audit([self.row(86400)],2,start=0,end=172800)
        self.assertEqual((r["matched"],r["excluded"]),(1,1))
        self.assertIsNone(r["folds"][0]["latest_training_maturity"])
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)

    def test_invalid_universe(self):
        for rows,total in (([],0),([self.row()],0)):
            with self.assertRaisesRegex(ValueError,"INVALID_INCREMENTAL_UNIVERSE"):
                m.audit(rows,total,start=0,end=172800)


if __name__=="__main__":
    unittest.main()
