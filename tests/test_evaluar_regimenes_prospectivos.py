import json
import unittest
from variables_prospectivas import ALL_FEATURE_NAMES
import evaluar_regimenes_prospectivos as m


class RegimeEvaluationTests(unittest.TestCase):
    def fixture(self):
        rows=[]
        for i in range(123):
            t=86400-120*60+i*60
            f={k:0. for k in ALL_FEATURE_NAMES}
            f.update(efficiency10=.8,atr5_to_atr14=1.,return1=.01)
            rows.append(dict(asset="A",signal_ts=t,maturity_ts=t+60,
                             features=f,outcome="CALL" if i%2==0 else "PUT"))
        predictions=[dict(asset=r["asset"],signal_ts=r["signal_ts"],
                          maturity_ts=r["maturity_ts"],fold_start=86400,
                          outcome=r["outcome"],probabilities={n:.7 for n in m.MODELS})
                     for r in rows if r["signal_ts"]>=86400]
        return rows,predictions

    def run_fixture(self,rows,predictions):
        return m.evaluate(rows,predictions,start=0,end=172800)

    def test_regime_count(self):
        rows,p=self.fixture()
        r=self.run_fixture(rows,p)
        self.assertEqual(len(r["regimes"]),12)
        self.assertEqual(r["matched_count"],3)
        self.assertEqual(r["regimes"]["TREND_UP:NORMAL"]["opportunities"],3)

    def test_reference_count(self):
        rows,p=self.fixture()
        self.assertEqual(len(self.run_fixture(rows,p)["overall"]["models"]),9)

    def test_missing_prediction(self):
        rows,p=self.fixture()
        with self.assertRaisesRegex(ValueError,"PREDICTION_COVERAGE_MISMATCH"):
            self.run_fixture(rows,p[:-1])

    def test_duplicate_prediction(self):
        rows,p=self.fixture()
        with self.assertRaisesRegex(ValueError,"INVALID_PREDICTION_ID"):
            self.run_fixture(rows,p+[p[0]])

    def test_wrong_label(self):
        rows,p=self.fixture()
        p[0]["outcome"]="PUT"
        with self.assertRaisesRegex(ValueError,"PREDICTION_SOURCE_MISMATCH"):
            self.run_fixture(rows,p)

    def test_wrong_maturity(self):
        rows,p=self.fixture()
        p[0]["maturity_ts"]+=60
        with self.assertRaisesRegex(ValueError,"PREDICTION_SOURCE_MISMATCH"):
            self.run_fixture(rows,p)

    def test_wrong_fold(self):
        rows,p=self.fixture()
        p[0]["fold_start"]=0
        with self.assertRaisesRegex(ValueError,"PREDICTION_SOURCE_MISMATCH"):
            self.run_fixture(rows,p)

    def test_invalid_probability(self):
        rows,p=self.fixture()
        p[0]["probabilities"]["M5"]=float("nan")
        with self.assertRaisesRegex(ValueError,"INVALID_PROBABILITY"):
            self.run_fixture(rows,p)

    def test_missing_model(self):
        rows,p=self.fixture()
        del p[0]["probabilities"]["M5"]
        with self.assertRaisesRegex(ValueError,"INVALID_PROBABILITY"):
            self.run_fixture(rows,p)

    def test_reference_actions(self):
        rows,p=self.fixture()
        s=self.run_fixture(rows,p)["overall"]["models"]
        self.assertEqual(s["CALL"]["wins"],2)
        self.assertEqual(s["PUT"]["wins"],1)
        self.assertEqual(s["PERSISTENCE"]["wins"],2)
        self.assertEqual(s["REVERSAL"]["wins"],1)
        self.assertEqual(s["CALL"]["pnl83"],.66)
        self.assertNotIn("brier",s["CALL"])

    def test_zero_return_abstains(self):
        rows,p=self.fixture()
        rows[-1]["features"]["return1"]=0.
        s=self.run_fixture(rows,p)["overall"]["models"]
        self.assertEqual(s["PERSISTENCE"]["selected"],2)
        self.assertEqual(s["REVERSAL"]["selected"],2)
        self.assertEqual(s["CALL"]["selected"],3)

    def test_flat_missing_retained(self):
        rows,p=self.fixture()
        for r,q,o in zip(rows[-2:],p[-2:],("FLAT","MISSING")):
            r["outcome"]=q["outcome"]=o
        s=self.run_fixture(rows,p)["overall"]["models"]["M7"]
        self.assertEqual((s["n"],s["flat"],s["missing"]),(1,1,1))

    def test_representative_selection(self):
        rows,p=self.fixture()
        rows+= [dict(r,asset="B") for r in rows]
        p+= [dict(r,asset="B") for r in p]
        r=self.run_fixture(rows,p)
        self.assertEqual(r["matched_count"],6)
        self.assertEqual(r["representative_minutes"]["opportunities"],3)

    def test_empty_regimes_retained(self):
        rows,p=self.fixture()
        r=self.run_fixture(rows,p)["regimes"]["LATERAL:NORMAL"]
        self.assertEqual(r["opportunities"],0)
        self.assertIsNone(r["models"]["M7"]["brier"])

    def test_flags_and_json(self):
        rows,p=self.fixture()
        r=self.run_fixture(rows,p)
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
