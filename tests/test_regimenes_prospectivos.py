import unittest
import json
from variables_prospectivas import ALL_FEATURE_NAMES
import regimenes_prospectivos as m


class RegimeTests(unittest.TestCase):
    def features(self,e=0.,v=1.):
        f={k:0. for k in ALL_FEATURE_NAMES}
        f.update(efficiency10=e,atr5_to_atr14=v)
        return f

    def row(self,i,asset="A",e=0.,v=1.):
        return dict(asset=asset,signal_ts=i*60,features=self.features(e,v))

    def test_trend_boundaries(self):
        for e,expected in ((.6,"TREND_UP"),(-.6,"TREND_DOWN"),
                           (.25,"LATERAL"),(-.25,"LATERAL"),
                           (.26,"TRANSITION"),(-.59,"TRANSITION")):
            self.assertEqual(m.classify(self.features(e),[1.]*120)["trend"],expected)

    def test_volatility(self):
        h=[.5]*40+[1.]*40+[1.5]*40
        for v,expected in ((.4,"COMPRESSION"),(.5,"NORMAL"),(1.,"NORMAL"),
                           (1.5,"EXPANSION"),(1.6,"EXPANSION")):
            self.assertEqual(m.classify(self.features(v=v),h)["volatility"],expected)

    def test_equal_thresholds(self):
        self.assertEqual(m.classify(self.features(),[1.]*120)["volatility"],"NORMAL")

    def test_insufficient_history(self):
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_REGIME_HISTORY"):
            m.classify(self.features(),[1.]*119)

    def test_invalid_efficiency(self):
        with self.assertRaisesRegex(ValueError,"INVALID_EFFICIENCY"):
            m.classify(self.features(e=1.1),[1.]*120)

    def test_warmup(self):
        rows=[self.row(i) for i in range(121)]
        result=m.assign(rows)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["signal_ts"],7200)

    def test_current_excluded_from_threshold(self):
        rows=[self.row(i) for i in range(120)]+[self.row(120,v=99.)]
        r=m.assign(rows)[0]
        self.assertEqual((r["low"],r["high"]),(1.,1.))
        self.assertEqual(r["volatility"],"EXPANSION")

    def test_future_invariance(self):
        rows=[self.row(i) for i in range(121)]
        self.assertEqual(m.assign(rows),m.assign(rows+[self.row(121,v=99.)])[:1])

    def test_label_invariance(self):
        rows=[self.row(i) for i in range(121)]
        altered=[dict(r,outcome="CALL" if i%2 else "PUT") for i,r in enumerate(rows)]
        self.assertEqual(m.assign(rows),m.assign(altered))

    def test_gap_reset(self):
        rows=[self.row(i) for i in range(121)]+[self.row(i) for i in range(122,243)]
        self.assertEqual([r["signal_ts"] for r in m.assign(rows)],[7200,14520])

    def test_assets_separate(self):
        rows=[self.row(i,a,v=v) for a,v in (("A",1.),("B",2.)) for i in range(121)]
        result=m.assign(rows)
        self.assertEqual([(r["asset"],r["low"]) for r in result],[("A",1.),("B",2.)])

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"INVALID_REGIME_ID"):
            m.assign([self.row(0),self.row(0)])

    def test_order_invariance(self):
        rows=[self.row(i) for i in range(122)]
        self.assertEqual(m.assign(rows),m.assign(rows[::-1]))

    def test_transitions_no_gap(self):
        rows=[self.row(i,e=.8) for i in range(122)]+[self.row(i,e=-.8) for i in range(123,245)]
        r=m.audit(rows)
        self.assertEqual(r["trend_transitions"],{"TREND_DOWN->TREND_DOWN":1,"TREND_UP->TREND_UP":1})

    def test_reconciliation(self):
        rows=[self.row(i) for i in range(125)]
        r=m.audit(rows)
        self.assertEqual(r["classified"],5)
        self.assertEqual(r["warmup_excluded"],120)
        for k in ("trend","volatility","joint"):
            self.assertEqual(sum(r["overall"][k].values()),5)
        self.assertEqual(len(r["overall"]["joint"]),12)
        self.assertEqual(sum(g["n"] for g in r["by_asset"].values()),5)
        self.assertEqual(sum(g["n"] for g in r["by_day"].values()),5)

    def test_empty(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_UNIVERSE"):
            m.audit([])

    def test_flags_json(self):
        r=m.audit([self.row(i) for i in range(121)])
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
