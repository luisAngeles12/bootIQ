import unittest
from variables_prospectivas import ALL_FEATURE_NAMES
from ventanas_prospectivas import folds, DAY


class FoldTests(unittest.TestCase):
    midnight = (1800000000//DAY)*DAY
    start = midnight-600
    end = midnight+2*DAY+600

    def row(self,t,asset="A",outcome="CALL"):
        return dict(asset=asset,signal_ts=t,maturity_ts=t+60,
                    features=dict.fromkeys(ALL_FEATURE_NAMES,0.0),outcome=outcome)

    def rows(self):
        t=self.midnight
        return [self.row(t-180),self.row(t-60),self.row(t),
                self.row(t+DAY-60),self.row(t+DAY),
                self.row(t+2*DAY)]

    def run_folds(self,rows=None,start=None,end=None):
        return folds(self.rows() if rows is None else rows,
                     start=self.start if start is None else start,
                     end=self.end if end is None else end)

    def test_daily_boundaries(self):
        fs=self.run_folds()
        self.assertEqual(len(fs),3)
        self.assertEqual([f.start for f in fs],
                         [self.midnight+i*DAY for i in range(3)])
        self.assertEqual(fs[-1].end,self.end)

    def test_strict_maturity(self):
        fs=self.run_folds()
        self.assertEqual(len(fs[0].training),1)
        self.assertTrue(all(r["maturity_ts"]<f.start for f in fs for r in f.training))

    def test_expanding_training(self):
        self.assertEqual([len(f.training) for f in self.run_folds()],[1,3,5])

    def test_prediction_coverage(self):
        fs=self.run_folds()
        self.assertEqual([len(f.prediction) for f in fs],[2,1,1])
        self.assertTrue(all(f.start<=r["signal_ts"]<f.end for f in fs for r in f.prediction))

    def test_no_labels_in_prediction(self):
        self.assertTrue(all(set(r)=={"asset","signal_ts","features"}
                            for f in self.run_folds() for r in f.prediction))

    def test_future_labels_do_not_change_first_fold(self):
        rows=self.rows()
        before=self.run_folds(rows)[0]
        rows[-1]["outcome"]="PUT"
        rows[2]["outcome"]="FLAT"
        self.assertEqual(before,self.run_folds(rows)[0])

    def test_prediction_features_copied(self):
        rows=self.rows()
        f=self.run_folds(rows)[0]
        rows[2]["features"]["body_fraction"]=1.0
        self.assertEqual(f.prediction[0]["features"]["body_fraction"],0.0)

    def test_flat_missing_not_training(self):
        rows=self.rows()
        rows[0]["outcome"]="FLAT"
        rows[1]["outcome"]="MISSING"
        self.assertEqual(len(self.run_folds(rows)[1].training),1)

    def test_order_invariance(self):
        rows=self.rows()
        self.assertEqual(self.run_folds(rows),self.run_folds(rows[::-1]))

    def test_multiple_assets_same_minute(self):
        rows=self.rows()+[self.row(self.midnight,"B")]
        self.assertEqual(len(self.run_folds(rows)[0].prediction),3)

    def test_duplicate_rejected(self):
        rows=self.rows()
        with self.assertRaisesRegex(ValueError,"INVALID_ROW_ID"):
            self.run_folds(rows+[rows[0]])

    def test_bad_maturity(self):
        rows=self.rows()
        rows[0]["maturity_ts"]+=60
        with self.assertRaisesRegex(ValueError,"INVALID_ROW_TIME"):
            self.run_folds(rows)

    def test_exclusive_end(self):
        with self.assertRaisesRegex(ValueError,"INVALID_ROW_TIME"):
            self.run_folds(self.rows()+[self.row(self.end-60)])

    def test_before_start(self):
        with self.assertRaisesRegex(ValueError,"INVALID_ROW_TIME"):
            self.run_folds(self.rows()+[self.row(self.start-60)])

    def test_bad_window(self):
        with self.assertRaisesRegex(ValueError,"INVALID_WINDOW"):
            self.run_folds(start=self.start+1)

    def test_bad_label(self):
        rows=self.rows()
        rows[0]["outcome"]="WIN"
        with self.assertRaisesRegex(ValueError,"INVALID_LABEL"):
            self.run_folds(rows)

    def test_bad_schema(self):
        rows=self.rows()
        rows[0]["features"].pop(ALL_FEATURE_NAMES[0])
        with self.assertRaisesRegex(ValueError,"INVALID_FEATURE_ROW"):
            self.run_folds(rows)

    def test_empty_periods_retained(self):
        fs=self.run_folds([])
        self.assertEqual(len(fs),3)
        self.assertTrue(all(not f.training and not f.prediction for f in fs))

    def test_no_prediction_in_initial_day(self):
        self.assertEqual(self.run_folds([self.row(self.start+60)],
                         end=self.midnight-60),())


if __name__=="__main__":
    unittest.main()
