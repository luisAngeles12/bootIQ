import unittest
import json
from copy import deepcopy
import evaluar_incrementales_prospectivos as m
from modelos_incrementales_prospectivos import BASE

class EvaluationTests(unittest.TestCase):
    def row(self,t=86400,a="A",outcome="CALL",p=.8):
        return dict(asset=a,signal_ts=t,maturity_ts=t+60,fold_start=t//86400*86400,
                    outcome=outcome,probabilities={n:.5 if n=="I0" else p for n in m.MODELS})

    def source(self):
        r=self.row()
        def original(t,outcome):
            return dict(asset="A",signal_ts=t,maturity_ts=t+60,outcome=outcome,
                        features={k:0. for k in BASE},
                        context=dict(trend="LATERAL",volatility="NORMAL"),patterns={})
        rows=[original(60,"CALL"),original(120,"PUT"),original(86400,"CALL")]
        source=dict(status="DEVELOPMENT_ONLY",models=list(m.MODELS),evaluation_sealed=True,
                    authorizes_trades=False,authorizes_learning=False,predictions=[r])
        return source,rows

    def reconcile(self,s,rows):
        return m.reconcile(s,rows,start=0,end=172800)

    def test_reconcile(self):
        s,rows=self.source()
        self.assertEqual(self.reconcile(s,rows),s["predictions"])

    def test_flags(self):
        s,rows=self.source()
        s["authorizes_trades"]=True
        with self.assertRaisesRegex(ValueError,"INVALID_REPORT"):
            self.reconcile(s,rows)

    def test_missing(self):
        s,rows=self.source()
        s["predictions"]=[]
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_PREDICTIONS"):
            self.reconcile(s,rows)

    def test_duplicate(self):
        s,rows=self.source()
        s["predictions"]*=2
        with self.assertRaisesRegex(ValueError,"PREDICTION_ID_MISMATCH"):
            self.reconcile(s,rows)

    def test_label(self):
        s,rows=self.source()
        s["predictions"][0]["outcome"]="PUT"
        with self.assertRaisesRegex(ValueError,"LABEL_MISMATCH"):
            self.reconcile(s,rows)

    def test_fold(self):
        s,rows=self.source()
        s["predictions"][0]["fold_start"]=0
        with self.assertRaisesRegex(ValueError,"PREDICTION_ID_MISMATCH"):
            self.reconcile(s,rows)

    def test_bad_probability(self):
        for v in (float("nan"),1.1,True):
            s,rows=self.source()
            s["predictions"][0]["probabilities"]["I5"]=v
            with self.assertRaisesRegex(ValueError,"INVALID_PROBABILITY"):
                self.reconcile(s,rows)

    def test_neutral(self):
        s,rows=self.source()
        s["predictions"][0]["probabilities"]["I0"]=.6
        with self.assertRaisesRegex(ValueError,"INVALID_PROBABILITY"):
            self.reconcile(s,rows)

    def test_ablation(self):
        rows=[self.row(),self.row(86460,outcome="PUT",p=.2)]
        s=m.probability_report(rows)
        self.assertEqual(len(s["deltas"]),7)
        self.assertAlmostEqual(s["deltas"]["I0->I2"]["brier"],-.21)
        self.assertEqual(s["models"]["I2"]["auc"],1.)

    def test_nonbinary(self):
        rows=[self.row(),self.row(86460,outcome="FLAT"),self.row(86520,outcome="MISSING")]
        s=m.economic(rows)["I2"]["75"]
        self.assertEqual((s["n"],s["flat"],s["missing"]),(1,1,1))
        self.assertAlmostEqual(s["binary_coverage"],1/3)
        self.assertAlmostEqual(s["pnl83_flat_loss"],-.17)
        self.assertEqual(m.probability_report(rows)["models"]["I2"]["n"],1)

    def test_confidence(self):
        s=m.economic([self.row(p=.6)])
        self.assertEqual(s["I2"]["60"]["selected"],1)
        self.assertEqual(s["I2"]["65"]["selected"],0)
        self.assertEqual(s["I0"]["55"]["selected"],0)

    def test_selector_before_confidence(self):
        r=m.audit([self.row(a="A",p=.5),self.row(a="B",p=.9)])
        self.assertEqual(r["universes"]["S0"]["overall"]["economic"]["I2"]["75"]["selected"],0)
        self.assertEqual(r["universes"]["S1"]["overall"]["economic"]["I2"]["75"]["selected"],1)

    def test_partitions(self):
        r=m.audit([self.row(),self.row(172800,a="B")])
        u=r["universes"]["ALL_ASSETS"]
        self.assertEqual(len(u["by_fold"]),2)
        self.assertEqual(len(u["by_asset"]),2)
        self.assertEqual(len(r["universes"]),5)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        json.dumps(r,allow_nan=False)

    def test_empty_binary(self):
        s=m.probability_report([self.row(outcome="FLAT")])
        self.assertIsNone(s["deltas"]["I0->I2"]["brier"])

if __name__=="__main__":
    unittest.main()
