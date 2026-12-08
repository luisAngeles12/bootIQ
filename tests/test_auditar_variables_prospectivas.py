import unittest
from unittest.mock import patch
from motor_causal_prospectivo import Candle
from variables_prospectivas import ALL_FEATURE_NAMES
import auditar_variables_prospectivas as m


class AuditTests(unittest.TestCase):
    t = 1800000000

    def candles(self, n=34, asset="A"):
        return [Candle(asset,self.t+60*i,10+i,10+i,11+i,9+i,1)
                for i in range(n)]

    def collect(self, candles=None, end=None):
        return m.collect(self.candles() if candles is None else candles,
                         start=self.t,end=self.t+35*60 if end is None else end)

    def row(self, i, asset="A", outcome="CALL"):
        f=dict.fromkeys(ALL_FEATURE_NAMES,0.0)
        f[ALL_FEATURE_NAMES[0]]=float(i)
        f[ALL_FEATURE_NAMES[1]]=float(2*i)
        f[ALL_FEATURE_NAMES[2]]=float(-i)
        return dict(asset=asset,signal_ts=self.t+i*60,
                    maturity_ts=self.t+(i+1)*60,features=f,outcome=outcome)

    def test_warmup(self):
        rows=self.collect()
        self.assertEqual(len(rows),4)
        self.assertEqual(rows[0]["signal_ts"],self.t+30*60)
        self.assertEqual(tuple(rows[0]["features"]),ALL_FEATURE_NAMES)

    def test_call_labels(self):
        self.assertTrue(all(r["outcome"]=="CALL" for r in self.collect()))

    def test_put_label(self):
        c=self.candles()
        x=c[30]
        c[30]=Candle("A",x.opened,35,35,36,34,1)
        self.assertEqual(self.collect(c)[0]["outcome"],"PUT")

    def test_flat_label(self):
        c=self.candles()
        x=c[30]
        c[30]=Candle("A",x.opened,39,39,40,38,1)
        self.assertEqual(self.collect(c)[0]["outcome"],"FLAT")

    def test_missing_label(self):
        c=self.candles()
        del c[30]
        rows=self.collect(c)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["outcome"],"MISSING")

    def test_exclusive_maturity(self):
        rows=self.collect(end=self.t+31*60)
        self.assertEqual(rows,[])

    def test_future_change_does_not_change_prior_features(self):
        c=self.candles()
        before=self.collect(c)[0]
        x=c[30]
        c[30]=Candle("A",x.opened,35,35,36,34,1)
        after=self.collect(c)[0]
        self.assertEqual(before["features"],after["features"])
        self.assertNotEqual(before["outcome"],after["outcome"])

    def test_multiple_assets(self):
        rows=self.collect(self.candles()+self.candles(asset="B"))
        self.assertEqual(len(rows),8)
        self.assertEqual(len({(r["asset"],r["signal_ts"]) for r in rows}),8)

    def test_duplicate_candle(self):
        c=self.candles()
        with self.assertRaisesRegex(ValueError,"DUPLICATE_CANDLE"):
            self.collect(c+[c[0]])

    def test_bad_feature_schema(self):
        with patch.object(m,"extract",return_value={}):
            with self.assertRaisesRegex(ValueError,"INVALID_FEATURE_ROW"):
                self.collect()

    def test_nonfinite_feature(self):
        f=dict.fromkeys(ALL_FEATURE_NAMES,0.0)
        f[ALL_FEATURE_NAMES[0]]=float("nan")
        with patch.object(m,"extract",return_value=f):
            with self.assertRaisesRegex(ValueError,"INVALID_FEATURE_ROW"):
                self.collect()

    def test_describe(self):
        s=m.describe([0,1,2,3,4])
        self.assertEqual(s["n"],5)
        self.assertEqual(s["mean"],2)
        self.assertEqual(s["median"],2)
        self.assertAlmostEqual(s["std"],2**.5)
        self.assertEqual(s["zero_count"],1)
        self.assertFalse(s["constant"])

    def test_describe_empty(self):
        self.assertIsNone(m.describe([]))

    def test_empty_audit(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_FEATURE_UNIVERSE"):
            m.audit([])

    def test_correlations(self):
        r=m.audit([self.row(i) for i in range(5)])
        self.assertEqual(r["correlation_pairs_tested"],3)
        self.assertEqual(len(r["high_correlations"]),3)
        self.assertEqual(len(r["constant_features"]),37)
        self.assertTrue(all(abs(x["pearson"])>.999999 for x in r["high_correlations"]))
        self.assertEqual(sum(x["pearson"]<0 for x in r["high_correlations"]),2)

    def test_all_constant(self):
        r=m.audit([self.row(0)])
        self.assertEqual(len(r["constant_features"]),40)
        self.assertEqual(r["correlation_pairs_tested"],0)
        self.assertEqual(r["high_correlations"],[])

    def test_group_reconciliation(self):
        rows=[self.row(0),self.row(1,"B","MISSING"),self.row(2,"B","FLAT")]
        r=m.audit(rows)
        self.assertEqual(r["feature_values"],120)
        self.assertEqual(r["outcomes"],{"CALL":1,"MISSING":1,"FLAT":1})
        self.assertEqual(r["groups"]["asset"]["B"]["n"],2)
        self.assertEqual(sum(g["n"] for g in r["groups"]["day"].values()),3)

    def test_no_authorization(self):
        r=m.audit([self.row(0)])
        self.assertEqual(r["status"],"DEVELOPMENT_ONLY")
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])


if __name__=="__main__":
    unittest.main()
