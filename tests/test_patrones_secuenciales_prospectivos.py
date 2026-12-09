import unittest
import json
from motor_causal_prospectivo import Candle, Opportunity
import patrones_secuenciales_prospectivos as m


class PatternTests(unittest.TestCase):
    def opportunity(self,last,prior=None):
        bars=[(10,10,11,9)]*30
        if prior is not None:
            bars[-22:-2]=[prior]*20
        bars[-len(last):]=last
        h=tuple(Candle("A",i*60,o,c,hi,lo,1.) for i,(o,c,hi,lo) in enumerate(bars))
        return Opportunity("A",1800,h)

    def test_rejection_call(self):
        o=self.opportunity([(10,10.5,11,8),(10.5,11.5,12,10)])
        self.assertEqual(m.patterns(o)["REJECTION_CONFIRM"],"CALL")

    def test_rejection_put(self):
        o=self.opportunity([(10,9.5,12,9),(9.5,8.5,10,8)])
        self.assertEqual(m.patterns(o)["REJECTION_CONFIRM"],"PUT")

    def test_rejection_requires_strict_confirmation(self):
        o=self.opportunity([(10,10.5,11,8),(10.5,11,12,10)])
        self.assertNotIn("REJECTION_CONFIRM",m.patterns(o))

    def test_breakout_call(self):
        o=self.opportunity([(10,12,12.5,9.5),(12,13,13.5,11.5)])
        self.assertEqual(m.patterns(o)["BREAKOUT_CONFIRM"],"CALL")

    def test_breakout_put(self):
        o=self.opportunity([(10,8,10.5,7.5),(8,7,8.5,6.5)])
        self.assertEqual(m.patterns(o)["BREAKOUT_CONFIRM"],"PUT")

    def test_false_breakout_put(self):
        o=self.opportunity([(10,12,12.5,9.5),(12,10,12.5,9.5)])
        self.assertEqual(m.patterns(o)["FALSE_BREAKOUT"],"PUT")

    def test_false_breakout_call(self):
        o=self.opportunity([(10,8,10.5,7.5),(8,10,10.5,7.5)])
        self.assertEqual(m.patterns(o)["FALSE_BREAKOUT"],"CALL")

    def test_boundary_not_breakout(self):
        o=self.opportunity([(10,11,12,9),(11,12,13,10)])
        self.assertNotIn("BREAKOUT_CONFIRM",m.patterns(o))
        self.assertNotIn("FALSE_BREAKOUT",m.patterns(o))

    def test_exhaustion_call(self):
        o=self.opportunity([(x,x,x+.2,x-.2) for x in (15,14,13,12,11,12)])
        self.assertEqual(m.patterns(o)["EXHAUSTION_RECOVERY"],"CALL")

    def test_exhaustion_put(self):
        o=self.opportunity([(x,x,x+.2,x-.2) for x in (11,12,13,14,15,14)])
        self.assertEqual(m.patterns(o)["EXHAUSTION_RECOVERY"],"PUT")

    def test_flat_interrupts_streak(self):
        o=self.opportunity([(x,x,x+.2,x-.2) for x in (15,14,14,12,11,12)])
        self.assertNotIn("EXHAUSTION_RECOVERY",m.patterns(o))

    def test_zero_range(self):
        o=self.opportunity([(10,10,10,10)]*2,prior=(10,10,10,10))
        self.assertEqual(m.patterns(o),{})

    def test_short_history(self):
        o=self.opportunity([(10,10,11,9)])
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_PATTERN_HISTORY"):
            m.patterns(Opportunity(o.asset,o.signal_ts,o.history[-29:]))

    def test_discontinuous_history(self):
        o=self.opportunity([(10,10,11,9)])
        with self.assertRaisesRegex(ValueError,"NONCAUSAL_OR_DISCONTINUOUS_HISTORY"):
            m.patterns(Opportunity(o.asset,o.signal_ts,o.history[:15]+o.history[16:]))

    def test_future_invariance(self):
        o=self.opportunity([(10,12,12.5,9.5),(12,13,13.5,11.5)])
        a=m.collect(o.history,start=0,end=1920)
        future=Candle("A",1800,13,1,14,.5,1)
        b=m.collect(o.history+(future,),start=0,end=1920)
        self.assertEqual(a,b[:len(a)])
        self.assertEqual(len(a),1)

    def test_gap_reset(self):
        h=tuple(Candle("A",i*60,10,10,11,9,1) for i in range(61) if i!=29)
        rows=m.collect(h,start=0,end=3840)
        self.assertEqual([r["signal_ts"] for r in rows],[3600,3660])

    def test_overlap_and_conflict(self):
        rows=[dict(asset="A",signal_ts=0,patterns={}),
              dict(asset="B",signal_ts=0,patterns={"REJECTION_CONFIRM":"CALL","FALSE_BREAKOUT":"PUT"})]
        r=m.audit(rows)
        self.assertEqual(r["overall"]["overlap"],{"0":1,"2":1})
        self.assertEqual(r["overall"]["any_pattern"],1)
        self.assertEqual(r["overall"]["opposing_directions"],1)
        self.assertEqual(r["overall"]["counts"]["FALSE_BREAKOUT"]["PUT"],1)
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)

    def test_empty(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_PATTERN_UNIVERSE"):
            m.audit([])


if __name__=="__main__":
    unittest.main()
