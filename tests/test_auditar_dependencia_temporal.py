import unittest
import json
from motor_causal_prospectivo import Candle
import auditar_dependencia_temporal as m


class TemporalTests(unittest.TestCase):
    t=1800000000

    def candle(self,i,price,asset="A"):
        return Candle(asset,self.t+i*60,price,price,price+1,price-1,1)

    def test_contiguous_returns(self):
        runs=m.segments([self.candle(0,10),self.candle(1,11),self.candle(2,12)])
        self.assertEqual(len(runs),1)
        self.assertEqual(len(runs[0][1]),2)
        self.assertAlmostEqual(runs[0][1][0][1],.1)

    def test_gap_breaks_returns(self):
        runs=m.segments([self.candle(0,10),self.candle(1,11),
                         self.candle(4,50),self.candle(5,55)])
        self.assertEqual([len(r) for _,r in runs],[1,1])
        self.assertEqual(m.summarize([r for _,r in runs])["lags"]["1"]["pairs"],0)

    def test_assets_not_joined(self):
        runs=m.segments([self.candle(i,10+i,a) for a in ("A","B") for i in range(2)])
        self.assertEqual(len(runs),2)
        self.assertEqual(m.summarize([r for _,r in runs])["lags"]["1"]["pairs"],0)

    def test_duplicate(self):
        c=self.candle(0,10)
        with self.assertRaisesRegex(ValueError,"DUPLICATE_CANDLE"):
            m.segments([c,c])

    def test_order_invariance(self):
        cs=[self.candle(i,10+i) for i in range(5)]
        self.assertEqual(m.audit(cs),m.audit(cs[::-1]))

    def test_pearson_positive(self):
        self.assertAlmostEqual(m.pearson([(1,2),(2,4),(3,6)]),1)

    def test_pearson_negative(self):
        self.assertAlmostEqual(m.pearson([(1,3),(2,2),(3,1)]),-1)

    def test_pearson_undefined(self):
        self.assertIsNone(m.pearson([(1,1)]))
        self.assertIsNone(m.pearson([(1,2),(1,3)]))

    def test_alternating(self):
        s=m.summarize([[(i*60,v) for i,v in enumerate([1,-1,1,-1])]])
        self.assertEqual(s["lags"]["1"]["persistence"],0)
        self.assertEqual(s["lags"]["2"]["persistence"],1)

    def test_flat_transitions(self):
        s=m.summarize([[(0,1),(60,0),(120,-1)]])
        self.assertEqual(s["lags"]["1"]["binary_pairs"],0)
        self.assertIsNone(s["lags"]["1"]["persistence"])
        self.assertEqual(s["lags"]["1"]["transitions"],{"FLAT_DOWN":1,"UP_FLAT":1})

    def test_streaks(self):
        s=m.summarize([[(i*60,v) for i,v in enumerate([1,1,0,1,-1,-1])]])
        self.assertEqual(s["streaks"],{"UP":{"1":1,"2":1},"DOWN":{"2":1}})

    def test_streak_gap(self):
        s=m.summarize([[(0,1),(60,1)],[(300,1)]])
        self.assertEqual(s["streaks"]["UP"],{"1":1,"2":1})

    def test_day_boundary(self):
        midnight=(self.t//86400+1)*86400
        cs=[Candle("A",midnight+i*60,10,10,11,9,1) for i in range(-3,2)]
        r=m.audit(cs)
        self.assertEqual(r["overall"]["returns"],4)
        self.assertEqual(len(r["by_day"]),2)
        self.assertEqual(sum(s["returns"] for s in r["by_day"].values()),4)
        self.assertEqual(sum(s["lags"]["1"]["pairs"] for s in r["by_day"].values()),2)

    def test_empty(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_CONTIGUOUS_RETURNS"):
            m.audit([self.candle(0,10)])

    def test_safety_and_json(self):
        r=m.audit([self.candle(0,10),self.candle(1,11)])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
