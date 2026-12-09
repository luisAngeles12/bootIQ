import math
import unittest
import metricas_probabilisticas_prospectivas as m


class MetricsTests(unittest.TestCase):
    def row(self,i,outcome="CALL",asset="A",fold=0):
        return dict(asset=asset,signal_ts=fold+i*60,
                    maturity_ts=fold+i*60+60,fold_start=fold,
                    outcome=outcome,probabilities={k:.7 for k in m.MODELS})

    def test_perfect_auc(self):
        self.assertEqual(m.metrics([0,1],[.1,.9])["auc"],1)

    def test_reverse_auc(self):
        self.assertEqual(m.metrics([0,1],[.9,.1])["auc"],0)

    def test_tied_auc(self):
        self.assertEqual(m.metrics([0,1,0,1],[.5]*4)["auc"],.5)

    def test_partial_ties(self):
        self.assertAlmostEqual(m.metrics([0,0,1,1],[.2,.5,.5,.8])["auc"],.875)

    def test_single_class(self):
        self.assertIsNone(m.metrics([1,1],[.5,.7])["auc"])

    def test_neutral_scores(self):
        r=m.metrics([0,1],[.5,.5])
        self.assertAlmostEqual(r["brier"],.25)
        self.assertAlmostEqual(r["log_loss"],math.log(2))
        self.assertEqual(r["ece"],0)

    def test_perfect_scores(self):
        r=m.metrics([0,1],[0,1])
        self.assertEqual(r["brier"],0)
        self.assertEqual(r["accuracy"],1)
        self.assertEqual(r["ece"],0)
        self.assertLess(r["log_loss"],1e-12)

    def test_wrong_extremes_finite(self):
        r=m.metrics([0,1],[1,0])
        self.assertEqual(r["brier"],1)
        self.assertTrue(math.isfinite(r["log_loss"]))
        self.assertGreater(r["log_loss"],30)

    def test_calibration(self):
        r=m.metrics([0,1],[.8,.8])
        self.assertAlmostEqual(r["ece"],.3)
        self.assertEqual(r["calibration"][8]["n"],2)
        self.assertEqual(sum(b["n"] for b in r["calibration"]),2)

    def test_endpoint_bin(self):
        self.assertEqual(m.metrics([1],[1])["calibration"][9]["n"],1)

    def test_empty(self):
        self.assertIsNone(m.metrics([],[])["brier"])

    def test_invalid_length(self):
        with self.assertRaisesRegex(ValueError,"INVALID_BINARY_SAMPLE"):
            m.metrics([1],[])

    def test_invalid_probability(self):
        for v in (float("nan"),float("inf"),-1,2):
            with self.assertRaisesRegex(ValueError,"INVALID_PROBABILITY"):
                m.metrics([1],[v])

    def test_matched_cohort(self):
        r=m.evaluate([self.row(0),self.row(1,"PUT"),self.row(2,"FLAT"),
                      self.row(3,"MISSING")])
        self.assertEqual(r["overall"]["opportunities"],4)
        self.assertEqual(r["overall"]["outcomes"]["FLAT"],1)
        for k in m.REFERENCES:
            self.assertEqual(r["overall"]["models"][k]["n"],2)
        self.assertEqual(r["overall"]["models"]["M5"]["brier_delta_vs_M5"],0)

    def test_grouping(self):
        r=m.evaluate([self.row(0),self.row(0,"PUT","B"),self.row(0,fold=86400)])
        self.assertEqual(len(r["by_fold"]),2)
        self.assertEqual(len(r["by_asset"]),2)
        self.assertEqual(sum(v["opportunities"] for v in r["by_fold"].values()),3)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError,"INVALID_PREDICTION_ID"):
            m.evaluate([self.row(0),self.row(0)])

    def test_bad_time(self):
        r=self.row(0)
        r["maturity_ts"]+=60
        with self.assertRaisesRegex(ValueError,"INVALID_PREDICTION_TIME"):
            m.evaluate([r])

    def test_bad_outcome(self):
        with self.assertRaisesRegex(ValueError,"INVALID_OUTCOME"):
            m.evaluate([self.row(0,"WIN")])

    def test_missing_model(self):
        r=self.row(0)
        del r["probabilities"]["M8"]
        with self.assertRaisesRegex(ValueError,"INVALID_PROBABILITY"):
            m.evaluate([r])

    def test_nonbinary_probability_still_validated(self):
        r=self.row(0,"MISSING")
        r["probabilities"]["M8"]=float("nan")
        with self.assertRaisesRegex(ValueError,"INVALID_PROBABILITY"):
            m.evaluate([r])

    def test_no_authorization(self):
        r=m.evaluate([self.row(0)])
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])


if __name__=="__main__":
    unittest.main()
