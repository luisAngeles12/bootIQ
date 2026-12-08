import unittest
from dataclasses import FrozenInstanceError, replace
from motor_causal_prospectivo import Candle, replay


class CausalReplayTests(unittest.TestCase):
    def setUp(self):
        self.start=1800000000
        self.end=self.start+600

    def candle(self,i,asset="EURUSD-OTC",close=11):
        return Candle(asset,self.start+i*60,10,close,max(12,close),9,1)

    def series(self,n=10):
        return [self.candle(i) for i in range(n)]

    def run_replay(self,rows,predictor=None,warmup=1,**kwargs):
        if predictor is None:
            predictor=lambda opportunities,matured:(opportunities[0].asset,"CALL")
        return replay(rows,predictor,start=kwargs.get("start",self.start),
                      end=kwargs.get("end",self.end),warmup=warmup)

    def test_future_mutation_preserves_prior_decisions(self):
        def predict(opportunities,matured):
            o=opportunities[0]
            return o.asset,"CALL" if o.history[-1].close>10 else "PUT"
        rows=self.series()
        changed=list(rows)
        changed[4]=self.candle(4,close=9.5)
        a=self.run_replay(rows,predict)
        b=self.run_replay(changed,predict)
        cutoff=self.start+300
        self.assertEqual([d for d in a["decisions"] if d.signal_ts<cutoff],
                         [d for d in b["decisions"] if d.signal_ts<cutoff])
        self.assertNotEqual(a["decisions"],b["decisions"])
        self.assertNotEqual(a["resolved"],b["resolved"])

    def test_strict_maturity_and_closed_history(self):
        seen={}
        def predict(opportunities,matured):
            o=opportunities[0]
            self.assertTrue(all(c.opened+60<=o.signal_ts for c in o.history))
            self.assertTrue(all(r.maturity_ts<o.signal_ts for r in matured))
            seen[o.signal_ts]=len(matured)
            return o.asset,"CALL"
        self.run_replay(self.series(),predict)
        self.assertEqual(seen[self.start+60],0)
        self.assertEqual(seen[self.start+120],0)
        self.assertEqual(seen[self.start+180],1)

    def test_maturity_survives_global_gap(self):
        seen={}
        def predict(opportunities,matured):
            o=opportunities[0]
            seen[o.signal_ts]=tuple(r.maturity_ts for r in matured)
            return o.asset,"CALL"
        self.run_replay([self.candle(i) for i in (0,1,5,6,7)],predict)
        self.assertIn(self.start+120,seen[self.start+360])

    def test_gap_resets_warmup(self):
        r=self.run_replay([self.candle(i) for i in (0,1,2,4,5,6,7)],warmup=3)
        self.assertEqual([t for a,t in r["eligible"]],[self.start+180,self.start+420,self.start+480])

    def test_missing_outcome_when_other_asset_present(self):
        r=self.run_replay([self.candle(0),self.candle(1,"GBPUSD-OTC")])
        self.assertEqual(len(r["missing"]),2)
        self.assertEqual(len(r["resolved"]),0)

    def test_missing_outcome_when_entire_minute_absent(self):
        r=self.run_replay([self.candle(0),self.candle(2)])
        self.assertEqual(len(r["missing"]),2)
        self.assertEqual(len(r["resolved"]),0)

    def test_no_cross_boundary_maturity(self):
        r=self.run_replay(self.series(),end=self.start+180)
        self.assertEqual(len(r["decisions"]),1)
        self.assertEqual(r["resolved"][0].maturity_ts,self.start+120)

    def test_warmup_before_start_no_prestart_decisions(self):
        r=self.run_replay(self.series(),warmup=3,start=self.start+240)
        self.assertEqual(r["decisions"][0].signal_ts,self.start+240)

    def test_insufficient_history(self):
        r=self.run_replay(self.series(2),warmup=3)
        self.assertEqual(r["eligible"],())
        self.assertEqual(r["decisions"],())

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"DUPLICATE_CANDLE"):
            self.run_replay([self.candle(0),self.candle(0)])

    def test_invalid_selection(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SELECTION"):
            self.run_replay(self.series(),lambda o,m:("UNKNOWN","CALL"))

    def test_invalid_action(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SELECTION"):
            self.run_replay(self.series(),lambda o,m:(o[0].asset,"BUY"))

    def test_abstention_preserves_eligible_universe(self):
        r=self.run_replay(self.series(),lambda o,m:None)
        self.assertEqual(len(r["eligible"]),8)
        self.assertEqual(r["decisions"],())

    def test_one_selection_per_minute(self):
        rows=self.series()+[self.candle(i,"GBPUSD-OTC") for i in range(10)]
        r=self.run_replay(rows)
        self.assertEqual(len(r["eligible"]),16)
        self.assertEqual(len(r["decisions"]),8)

    def test_outcome_directions(self):
        r=self.run_replay([self.candle(0,close=10),self.candle(1,close=11),
                           self.candle(2,close=10),self.candle(3,close=10)])
        self.assertEqual([x.outcome for x in r["resolved"]],["CALL","PUT","FLAT"])

    def test_invalid_ohlcv(self):
        with self.assertRaisesRegex(ValueError,"INVALID_OHLCV"):
            replace(self.candle(0),high=8)

    def test_immutable_history(self):
        def predict(o,m):
            with self.assertRaises(FrozenInstanceError):
                o[0].history[0].close=999
            return None
        self.run_replay(self.series(),predict)

    def test_invalid_window(self):
        with self.assertRaisesRegex(ValueError,"INVALID_WINDOW"):
            self.run_replay(self.series(),end=self.start+1)

    def test_invalid_warmup(self):
        with self.assertRaisesRegex(ValueError,"INVALID_WARMUP"):
            self.run_replay(self.series(),warmup=0)

    def test_never_authorizes(self):
        r=self.run_replay(self.series())
        self.assertEqual(r["status"],"DEVELOPMENT_ONLY")
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])


if __name__=="__main__":
    unittest.main()
