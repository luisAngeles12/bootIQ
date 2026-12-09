import unittest
from unittest.mock import patch
from variables_prospectivas import ALL_FEATURE_NAMES
from ventanas_prospectivas import DAY
import ejecutar_walk_forward_prospectivo as m


class WalkForwardTests(unittest.TestCase):
    t=(1800000000//DAY)*DAY
    start=t-600
    end=t+DAY+600

    def row(self,t,i,outcome,asset="A"):
        f=dict.fromkeys(ALL_FEATURE_NAMES,0.0)
        f["body_fraction"]=i/10
        return dict(asset=asset,signal_ts=t,maturity_ts=t+60,
                    features=f,outcome=outcome)

    def rows(self):
        t=self.t
        return [self.row(t-360,0,"PUT"),self.row(t-300,1,"CALL"),
                self.row(t-240,2,"PUT"),self.row(t-180,3,"CALL"),
                self.row(t-60,4,"CALL"),self.row(t,5,"PUT"),
                self.row(t+60,6,"CALL"),self.row(t+120,7,"FLAT"),
                self.row(t+180,8,"MISSING"),self.row(t+DAY,9,"CALL")]

    def run_report(self,rows=None):
        return m.run(self.rows() if rows is None else rows,start=self.start,end=self.end)

    def test_coverage(self):
        r=self.run_report()
        self.assertEqual(r["opportunities"],5)
        self.assertEqual(r["outcomes"],{"CALL":2,"PUT":1,"FLAT":1,"MISSING":1})
        self.assertEqual([f["prediction_count"] for f in r["folds"]],[4,1])

    def test_training_maturity(self):
        r=self.run_report()
        self.assertEqual([f["training_count"] for f in r["folds"]],[4,7])
        self.assertTrue(all(f["latest_training_maturity"]<f["start"] for f in r["folds"]))

    def test_common_models(self):
        r=self.run_report()
        for p in r["predictions"]:
            self.assertEqual(set(p["probabilities"]),set(m.MODELS))
            self.assertTrue(all(0<=v<=1 for v in p["probabilities"].values()))
        for f in r["folds"]:
            self.assertTrue(all(x["training_count"]==f["training_count"] for x in f["models"].values()))

    def test_future_labels_do_not_change_first_fold(self):
        rows=self.rows()
        before=self.run_report(rows)
        rows[5]["outcome"]="CALL"
        rows[-1]["outcome"]="PUT"
        after=self.run_report(rows)
        self.assertEqual(before["folds"][0],after["folds"][0])
        self.assertEqual([p["probabilities"] for p in before["predictions"][:4]],
                         [p["probabilities"] for p in after["predictions"][:4]])
        self.assertNotEqual(before["predictions"][0]["outcome"],after["predictions"][0]["outcome"])

    def test_later_fold_learns_matured_labels(self):
        rows=self.rows()
        before=self.run_report(rows)
        rows[5]["outcome"]="CALL"
        after=self.run_report(rows)
        self.assertNotEqual(before["folds"][1]["models"]["M5"]["prior_call"],
                            after["folds"][1]["models"]["M5"]["prior_call"])

    def test_repeatability(self):
        rows=self.rows()
        self.assertEqual(self.run_report(rows),self.run_report(rows[::-1]))

    def test_duplicate_rejected(self):
        rows=self.rows()
        with self.assertRaisesRegex(ValueError,"INVALID_ROW_ID"):
            self.run_report(rows+[rows[-1]])

    def test_insufficient_training_rejected(self):
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_TRAINING"):
            self.run_report(self.rows()[4:])

    def test_invalid_probability_rejected(self):
        with patch("modelos_probabilisticos_prospectivos.ProbabilityModel.predict_call",
                   return_value=float("nan")):
            with self.assertRaisesRegex(ValueError,"INVALID_PROBABILITY"):
                self.run_report()

    def test_no_authorization(self):
        r=self.run_report()
        self.assertEqual(r["status"],"DEVELOPMENT_ONLY")
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])

    def test_serializable(self):
        import json
        json.dumps(self.run_report(),allow_nan=False)


if __name__=="__main__":
    unittest.main()
