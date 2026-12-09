import unittest
import evaluar_confianza_prospectiva as m


class ConfidenceTests(unittest.TestCase):
    def row(self,t,asset="A",outcome="CALL",p=.8):
        return dict(asset=asset,signal_ts=t,maturity_ts=t+60,
                    fold_start=t//86400*86400,outcome=outcome,
                    probabilities={k:p for k in m.REFERENCES[1:]})

    def test_one_per_minute(self):
        r=m.report([self.row(0,"B","PUT"),self.row(0,"A"),self.row(60)])
        self.assertEqual(r["representative_minutes"],2)
        self.assertEqual(r["confidence_cohorts"]["M6"]["50"]["wins"],2)

    def test_representative_ignores_scores(self):
        r=m.report([self.row(0,"A","PUT",.51),self.row(0,"B","CALL",.99)])
        self.assertEqual(r["confidence_cohorts"]["M6"]["60"]["selected"],0)

    def test_outcome_accounting(self):
        rows=[self.row(0),self.row(60,outcome="PUT"),
              self.row(120,outcome="FLAT"),self.row(180,outcome="MISSING")]
        s=m.report(rows)["confidence_cohorts"]["M6"]["60"]
        self.assertEqual((s["wins"],s["losses"],s["flat"],s["missing"]),(1,1,1,1))
        self.assertEqual(s["winrate"],.5)
        self.assertEqual(s["pnl83_units"],-.17)
        self.assertEqual(s["pnl75_units"],-.25)
        self.assertEqual(s["pnl83_flat_loss_units"],-1.17)

    def test_put_direction(self):
        s=m.report([self.row(0,outcome="PUT",p=.2)])["confidence_cohorts"]["M8"]["75"]
        self.assertEqual(s["wins"],1)

    def test_threshold_inclusive(self):
        s=m.report([self.row(0,p=.6)])["confidence_cohorts"]["M6"]
        self.assertEqual(s["60"]["selected"],1)
        self.assertEqual(s["65"]["selected"],0)

    def test_empty_selection(self):
        s=m.report([self.row(0,p=.51)])["confidence_cohorts"]["M5"]["75"]
        self.assertIsNone(s["winrate"])
        self.assertIsNone(s["wilson_lower"])
        self.assertEqual(s["pnl83_units"],0)

    def test_coverage_denominators(self):
        s=m.report([self.row(0,"A"),self.row(0,"B"),self.row(60,p=.51)])["confidence_cohorts"]["M6"]["60"]
        self.assertEqual(s["coverage"],.5)
        self.assertAlmostEqual(s["asset_minute_coverage"],1/3)

    def test_fold_reconciliation(self):
        s=m.report([self.row(0),self.row(86400,p=.51)])["confidence_cohorts"]["M7"]["60"]
        self.assertEqual(sum(f["selected"] for f in s["by_fold"].values()),s["selected"])

    def test_neutral_tie(self):
        s=m.report([self.row(0)])["confidence_cohorts"]["NEUTRAL"]
        self.assertEqual(s["50"]["wins"],1)
        self.assertEqual(s["55"]["selected"],0)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError,"INVALID_PREDICTION_ID"):
            m.report([self.row(0),self.row(0)])

    def test_order_invariance(self):
        rows=[self.row(0,"B"),self.row(0,"A"),self.row(60)]
        self.assertEqual(m.report(rows),m.report(rows[::-1]))

    def test_no_authorization(self):
        r=m.report([self.row(0)])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])


if __name__=="__main__":
    unittest.main()
