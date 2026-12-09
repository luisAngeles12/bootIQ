import json
import unittest
from motor_causal_prospectivo import Candle
import auditar_dependencia_condicionada as m


class ConditionalTests(unittest.TestCase):
    t=1800000000

    def candles(self,n=160,asset="A",start=0):
        return [Candle(asset,self.t+60*(start+i),100+i,100+i,101+i,99+i,1)
                for i in range(n)]

    def test_warmup(self):
        rows=m.contexts(self.candles())
        self.assertEqual(rows[0]["signal_ts"],self.t+135*60)
        self.assertEqual(len(rows),26)

    def test_prior_only(self):
        cs=self.candles()
        first=m.contexts(cs[:135])[0]
        full=m.contexts(cs)[0]
        self.assertEqual({k:v for k,v in first.items() if k!="outcome"},
                         {k:v for k,v in full.items() if k!="outcome"})
        self.assertEqual(first["outcome"],"MISSING")
        self.assertEqual(full["outcome"],"UP")

    def test_volatility_thresholds(self):
        rows=m.contexts(self.candles())
        self.assertTrue(all(r["volatility_low"]<=r["volatility_high"] for r in rows))
        self.assertEqual(rows[0]["volatility"],"LOW")

    def test_gap_resets(self):
        rows=m.contexts(self.candles(135)+self.candles(135,start=200))
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r["outcome"]=="MISSING" for r in rows))

    def test_assets_separate(self):
        rows=m.contexts(self.candles(135,"A")+self.candles(135,"B"))
        self.assertEqual(len(rows),2)
        self.assertEqual({r["asset"] for r in rows},{"A","B"})

    def test_duplicate(self):
        cs=self.candles()
        with self.assertRaisesRegex(ValueError,"DUPLICATE_CANDLE"):
            m.contexts(cs+[cs[0]])

    def test_order_invariance(self):
        cs=self.candles()
        self.assertEqual(m.contexts(cs),m.contexts(cs[::-1]))

    def test_range_expansion(self):
        cs=self.candles(135)
        c=cs[-1]
        cs[-1]=Candle(c.asset,c.opened,c.open,c.close,c.close+10,c.close-10,1)
        self.assertEqual(m.contexts(cs)[0]["range"],"EXPANSION")

    def test_range_contraction(self):
        cs=self.candles(135)
        c=cs[-1]
        cs[-1]=Candle(c.asset,c.opened,c.open,c.close,c.close,c.close,1)
        self.assertEqual(m.contexts(cs)[0]["range"],"CONTRACTION")

    def test_streak(self):
        self.assertEqual(m.contexts(self.candles())[0]["streak"],"4+")

    def test_flat_resets(self):
        cs=self.candles(137)
        c=cs[135]
        p=cs[134].close
        cs[135]=Candle(c.asset,c.opened,p,p,p+1,p-1,1)
        rows=m.contexts(cs)
        self.assertEqual(rows[0]["outcome"],"FLAT")
        self.assertEqual(rows[1]["streak"],"1")

    def test_family_coverage(self):
        r=m.audit(self.candles())
        for family in r["families"].values():
            self.assertEqual(sum(x["opportunities"] for x in family.values()),26)
        self.assertEqual(r["overall"]["same"],25)
        self.assertEqual(r["overall"]["missing"],1)

    def test_empty(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_CONTEXTS"):
            m.audit(self.candles(10))

    def test_flags_json(self):
        r=m.audit(self.candles())
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
