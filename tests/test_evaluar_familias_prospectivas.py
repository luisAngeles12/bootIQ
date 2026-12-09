import unittest
import json
from variables_prospectivas import ALL_FEATURE_NAMES
import evaluar_familias_prospectivas as m


class FamilyTests(unittest.TestCase):
    def row(self,t,v,outcome="CALL",asset="A"):
        return dict(asset=asset,signal_ts=t,maturity_ts=t+60,outcome=outcome,
                    features={k:float(v) for k in ALL_FEATURE_NAMES})

    def training(self):
        return [self.row(60,1,"PUT"),self.row(120,2,"CALL"),
                self.row(180,3,"CALL"),self.row(240,0,"PUT")]

    def test_schema(self):
        names=tuple(k for f in m.FAMILIES.values() for k in f)
        self.assertEqual(names,ALL_FEATURE_NAMES)
        self.assertEqual(len(set(names)),40)

    def test_family_isolation(self):
        for name in m.FAMILIES:
            model=m.fit_family(self.training(),cutoff=600,family=name)
            self.assertEqual(model.names,m.FAMILIES[name])

    def test_future_and_boundary_excluded(self):
        rows=self.training()
        a=m.fit_family(rows,cutoff=600,family="GEOMETRY")
        b=m.fit_family(rows+[self.row(540,999),self.row(600,999)],cutoff=600,family="GEOMETRY")
        self.assertEqual(a,b)

    def test_nonbinary_excluded(self):
        rows=self.training()
        a=m.fit_family(rows,cutoff=600,family="MOMENTUM")
        b=m.fit_family(rows+[self.row(300,999,"FLAT"),self.row(360,999,"MISSING")],
                       cutoff=600,family="MOMENTUM")
        self.assertEqual(a,b)

    def test_constants(self):
        rows=self.training()
        k=m.FAMILIES["GEOMETRY"][0]
        for r in rows:
            r["features"][k]=1.
        model=m.fit_family(rows,cutoff=600,family="GEOMETRY")
        self.assertIn(k,model.constants)
        self.assertNotIn(k,model.names)

    def test_all_constant(self):
        model=m.fit_family([self.row(60,1,"PUT"),self.row(120,1,"CALL")],
                           cutoff=600,family="LEVELS")
        self.assertEqual(model.names,())
        self.assertAlmostEqual(model.predict(self.row(180,9)["features"]),.5)

    def test_unrelated_features_do_not_change_prediction(self):
        model=m.fit_family(self.training(),cutoff=600,family="GEOMETRY")
        f=self.row(600,2)["features"]
        original=model.predict(f)
        for k in m.FAMILIES["MOMENTUM"]:
            f[k]=999.
        self.assertEqual(model.predict(f),original)

    def test_single_class(self):
        with self.assertRaisesRegex(ValueError,"TRAINING_SINGLE_CLASS"):
            m.fit_family([self.row(60,1),self.row(120,2)],cutoff=600,family="LEVELS")

    def test_insufficient(self):
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_TRAINING"):
            m.fit_family([self.row(60,1)],cutoff=600,family="LEVELS")

    def test_invalid_family(self):
        with self.assertRaisesRegex(ValueError,"INVALID_FAMILY"):
            m.fit_family(self.training(),cutoff=600,family="UNKNOWN")

    def test_metrics_and_tie(self):
        rows=[dict(outcome=o,probabilities={n:.5 for n in m.NAMES})
              for o in ("CALL","PUT","FLAT","MISSING")]
        s=m.summarize(rows)
        self.assertEqual(s["opportunities"],4)
        for v in s["models"].values():
            self.assertEqual(v["n"],2)
            self.assertEqual(v["wins"],1)
            self.assertEqual(v["losses"],1)
            self.assertEqual(v["pnl83"],-.17)
            self.assertEqual(v["pnl75"],-.25)

    def test_empty_binary(self):
        s=m.summarize([dict(outcome="FLAT",probabilities={n:.5 for n in m.NAMES})])
        self.assertIsNone(s["models"]["M5"]["brier"])
        self.assertIsNone(s["models"]["M5"]["brier_delta_vs_NEUTRAL"])

    def test_matched_run(self):
        rows=self.training()+[self.row(86400,2,"CALL","A"),
                              self.row(86400,1,"PUT","B"),
                              self.row(86460,1,"PUT","A")]
        r=m.run(rows,start=0,end=172800)
        self.assertEqual(r["overall"]["opportunities"],3)
        self.assertEqual(r["representative_minutes"]["opportunities"],2)
        self.assertEqual(r["representative_minutes"]["outcomes"],{"CALL":1,"PUT":1})
        self.assertEqual(set(r["overall"]["models"]),set(m.NAMES))
        self.assertEqual(r["folds"][0]["training_count"],4)
        self.assertLess(r["folds"][0]["latest_training_maturity"],86400)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        json.dumps(r,allow_nan=False)

    def test_duplicate_rejected(self):
        rows=self.training()
        with self.assertRaisesRegex(ValueError,"INVALID_ROW_ID"):
            m.run(rows+[rows[0]],start=0,end=172800)


if __name__=="__main__":
    unittest.main()
