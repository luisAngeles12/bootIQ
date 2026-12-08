import unittest
from unittest.mock import patch
from motor_causal_prospectivo import Candle, Opportunity, replay
import referencias_prospectivas as r


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.t=1800000000

    def opportunity(self,asset="EURUSD-OTC",values=None,t=None):
        if t is None:
            t=self.t
        if values is None:
            values=list(range(10,40))
        history=tuple(Candle(asset,t-60*(len(values)-i),v,v,v+1,v-1,1)
                      for i,v in enumerate(values))
        return Opportunity(asset,t,history)

    def test_common_asset(self):
        options=(self.opportunity(),self.opportunity("GBPUSD-OTC"))
        chosen={r.reference(name)(options,())[0] for name in r.MODELS}
        self.assertEqual(chosen,{r.choose_common(options).asset})

    def test_order_invariance(self):
        options=(self.opportunity(),self.opportunity("GBPUSD-OTC"))
        self.assertEqual(r.choose_common(options),r.choose_common(options[::-1]))

    def test_common_selection_ignores_price(self):
        a=(self.opportunity(),self.opportunity("GBPUSD-OTC"))
        b=(self.opportunity(values=[10]*30),self.opportunity("GBPUSD-OTC",values=[20]*30))
        self.assertEqual(r.choose_common(a).asset,r.choose_common(b).asset)

    def test_neutral_reproducible(self):
        o=self.opportunity()
        self.assertEqual(r.neutral(o),r.neutral(o))
        self.assertIn(r.neutral(o),("CALL","PUT"))

    def test_neutral_ignores_prices(self):
        self.assertEqual(r.neutral(self.opportunity()),r.neutral(self.opportunity(values=[10]*30)))

    def test_persistence_rising(self):
        self.assertEqual(r.reference("M1_PERSISTENCE")((self.opportunity(),),())[1],"CALL")

    def test_persistence_falling(self):
        o=self.opportunity(values=list(range(40,10,-1)))
        self.assertEqual(r.reference("M1_PERSISTENCE")((o,),())[1],"PUT")

    def test_reversal_rising(self):
        self.assertEqual(r.reference("M2_REVERSAL")((self.opportunity(),),())[1],"PUT")

    def test_reversal_falling(self):
        o=self.opportunity(values=list(range(40,10,-1)))
        self.assertEqual(r.reference("M2_REVERSAL")((o,),())[1],"CALL")

    def test_recent_direction_not_last_move(self):
        o=self.opportunity(values=[10]*24+[10,12,14,16,18,17])
        self.assertEqual(r.reference("M3_RECENT_DIRECTION")((o,),())[1],"CALL")
        self.assertEqual(r.reference("M1_PERSISTENCE")((o,),())[1],"PUT")

    def test_flat_falls_back_to_neutral(self):
        o=self.opportunity(values=[10]*30)
        for name in r.MODELS:
            self.assertEqual(r.reference(name)((o,),())[1],r.neutral(o))

    def test_unknown_model(self):
        with self.assertRaisesRegex(ValueError,"UNKNOWN_REFERENCE"):
            r.reference("UNKNOWN")

    def test_future_mutation_does_not_change_prior_decisions(self):
        candles=[Candle("EURUSD-OTC",self.t+i*60,10,11,12,9,1) for i in range(40)]
        changed=list(candles)
        changed[35]=Candle("EURUSD-OTC",self.t+35*60,10,9,12,8,1)
        for name in r.MODELS:
            with self.subTest(name=name):
                a=replay(candles,r.reference(name),start=self.t,end=self.t+2400,warmup=30)
                b=replay(changed,r.reference(name),start=self.t,end=self.t+2400,warmup=30)
                cutoff=self.t+36*60
                self.assertEqual([d for d in a["decisions"] if d.signal_ts<cutoff],
                                 [d for d in b["decisions"] if d.signal_ts<cutoff])

    def test_run_common_universe_and_no_authorization(self):
        candles=[Candle(asset,self.t+i*60,10,10+i/100,12,9,1)
                 for asset in ("EURUSD-OTC","GBPUSD-OTC") for i in range(40)]
        with patch.object(r,"FRONTERA",self.t),patch.object(r,"CORTE_DESARROLLO",self.t+2400):
            report=r.run(candles)
        self.assertEqual(set(report["models"]),set(r.MODELS))
        counts={x["common_resolved_selections"] for x in report["models"].values()}
        self.assertEqual(counts,{9})
        self.assertEqual(report["models"]["M0_NEUTRAL"]["delta_pnl_83_vs_m0"],0)
        self.assertEqual(report["status"],"DEVELOPMENT_ONLY")
        self.assertTrue(report["evaluation_sealed"])
        self.assertFalse(report["authorizes_trades"])
        self.assertFalse(report["authorizes_learning"])


if __name__=="__main__":
    unittest.main()
