import unittest
import json
import diagnosticar_confianza_prospectiva as m


class DiagnosticTests(unittest.TestCase):
    def row(self,i,p=.7,q=.4,outcome="CALL",fold=0,asset="A"):
        return dict(asset=asset,signal_ts=fold+i*60,maturity_ts=fold+(i+1)*60,
                    fold_start=fold,outcome=outcome,
                    probabilities={name:q if name=="M5" else p for name in m.MODELS})

    def test_identity(self):
        rows=[self.row(0,.7),self.row(1,.2,outcome="PUT")]
        s=m.decompose(rows,"M6")
        self.assertAlmostEqual(s["brier_excess"],s["prior_penalty"]+
                               s["deviation_squared"]+s["interaction_term"])
        self.assertAlmostEqual(s["brier_excess"],s["original"]["brier"]-.25)

    def test_prior_only(self):
        s=m.decompose([self.row(0),self.row(1,outcome="PUT")],"M5")
        self.assertAlmostEqual(s["prior_penalty"],.01)
        self.assertEqual(s["deviation_squared"],0)
        self.assertEqual(s["interaction_term"],0)

    def test_neutral_reference(self):
        s=m.decompose([self.row(0,.5,.5),self.row(1,.5,.5,"PUT")],"M6")
        self.assertAlmostEqual(s["brier_excess"],0)
        self.assertEqual(s["probability_variance"],0)

    def test_centering(self):
        s=m.decompose([self.row(0,.4,.4),self.row(1,.4,.4,"PUT")],"M6")
        self.assertAlmostEqual(s["neutral_centered_diagnostic"]["mean_probability"],.5)
        self.assertAlmostEqual(s["neutral_centered_diagnostic"]["brier"],.25)

    def test_centering_clips(self):
        s=m.decompose([self.row(0,.99,.1)],"M6")
        self.assertEqual(s["neutral_centered_diagnostic"]["mean_probability"],1)

    def test_confidence_counts(self):
        rows=[self.row(0,.8),self.row(1,.2,outcome="PUT"),self.row(2,.51)]
        s=m.decompose(rows,"M7")
        self.assertEqual(s["confident_binary"],2)
        self.assertEqual(s["confident_accuracy"],1)
        self.assertAlmostEqual(s["confident_mean"],.8)

    def test_no_confidence(self):
        s=m.decompose([self.row(0,.51)],"M8")
        self.assertEqual(s["confident_binary"],0)
        self.assertIsNone(s["confident_accuracy"])
        self.assertIsNone(s["confident_mean"])

    def test_exclude_nonbinary(self):
        rows=[self.row(0),self.row(1,outcome="FLAT"),self.row(2,outcome="MISSING")]
        self.assertEqual(m.decompose(rows,"M6")["n"],1)

    def test_empty_binary(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_BINARY_COHORT"):
            m.decompose([self.row(0,outcome="FLAT")],"M6")

    def test_nonconstant_prior(self):
        with self.assertRaisesRegex(ValueError,"NONCONSTANT_FOLD_PRIOR"):
            m.decompose([self.row(0,q=.4),self.row(1,q=.45)],"M6")

    def test_weighted_pooling(self):
        rows=[self.row(0,.7,.4),self.row(0,.5,.5,fold=86400),
              self.row(1,.5,.5,"PUT",fold=86400)]
        r=m.diagnose(rows)
        parts=[f["models"]["M6"] for f in r["by_fold"].values()]
        self.assertEqual(r["pooled_decomposition"]["M6"]["n"],3)
        self.assertAlmostEqual(r["pooled_decomposition"]["M6"]["brier_excess"],
                               sum(p["n"]*p["brier_excess"] for p in parts)/3)

    def test_all_models(self):
        r=m.diagnose([self.row(0),self.row(1,outcome="PUT")])
        self.assertEqual(set(r["pooled_decomposition"]),set(m.MODELS))

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError,"INVALID_PREDICTION_ID"):
            m.diagnose([self.row(0),self.row(0)])

    def test_flags_and_json(self):
        r=m.diagnose([self.row(0)])
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
