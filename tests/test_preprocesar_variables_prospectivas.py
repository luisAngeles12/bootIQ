import unittest
from dataclasses import FrozenInstanceError
from variables_prospectivas import ALL_FEATURE_NAMES, BASE_NAMES
from preprocesar_variables_prospectivas import fit, eligible_training


class PreprocessorTests(unittest.TestCase):
    t=1800000000
    cutoff=t+300

    def row(self,i,outcome="CALL",asset="A"):
        f=dict.fromkeys(ALL_FEATURE_NAMES,0.0)
        f["body_fraction"]=float(i)
        f["upper_wick_fraction"]=float(2*i)
        f["lower_wick_fraction"]=float(-i)
        f["signed_body_expansion"]=float(i*i)
        return dict(asset=asset,signal_ts=self.t+i*60,
                    maturity_ts=self.t+(i+1)*60,features=f,outcome=outcome)

    def rows(self):
        return [self.row(i) for i in range(4)]

    def fitted(self,mode="V1-FULL",rows=None):
        return fit(self.rows() if rows is None else rows,cutoff=self.cutoff,mode=mode)

    def test_strict_maturity(self):
        self.assertEqual(len(eligible_training(self.rows()+[self.row(4)],self.cutoff)),4)

    def test_future_ignored(self):
        a=self.fitted()
        future=self.row(5)
        future["features"]["body_fraction"]=1e100
        self.assertEqual(a,self.fitted(rows=self.rows()+[future]))

    def test_flat_missing_excluded(self):
        rows=[self.row(0),self.row(1,"FLAT"),self.row(2,"MISSING"),self.row(3,"PUT")]
        self.assertEqual(self.fitted(rows=rows).training_count,2)

    def test_normalization(self):
        p=self.fitted()
        self.assertAlmostEqual(p.means[0],1.5)
        self.assertAlmostEqual(p.scales[0],1.25**.5)
        self.assertAlmostEqual(p.transform(self.row(3)["features"])[0],1.5/(1.25**.5))

    def test_constant_features(self):
        p=self.fitted()
        self.assertEqual(len(p.names),4)
        self.assertEqual(len(p.constants),36)

    def test_base_schema(self):
        p=self.fitted("V1-BASE")
        self.assertTrue(set(p.names)<=set(BASE_NAMES))
        self.assertNotIn("signed_body_expansion",p.names)
        self.assertEqual(len(p.names),3)

    def test_reduction(self):
        p=self.fitted("V1-REDUCED")
        self.assertIn("body_fraction",p.names)
        self.assertNotIn("upper_wick_fraction",p.names)
        self.assertNotIn("lower_wick_fraction",p.names)
        self.assertEqual(p.redundant[0][:2],("upper_wick_fraction","body_fraction"))
        self.assertAlmostEqual(p.redundant[1][2],-1)

    def test_order_invariance(self):
        self.assertEqual(self.fitted("V1-REDUCED"),self.fitted("V1-REDUCED",self.rows()[::-1]))

    def test_immutable(self):
        p=self.fitted()
        with self.assertRaises(FrozenInstanceError):
            p.cutoff=0

    def test_transform_does_not_refit(self):
        p=self.fitted()
        before=p.means
        p.transform(self.row(20)["features"])
        self.assertEqual(p.means,before)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"DUPLICATE_TRAINING_ROW"):
            self.fitted(rows=self.rows()+[self.row(0)])

    def test_bad_maturity(self):
        r=self.row(0)
        r["maturity_ts"]+=60
        with self.assertRaisesRegex(ValueError,"INVALID_TRAINING_TIME"):
            self.fitted(rows=[r]+self.rows()[1:])

    def test_bad_cutoff(self):
        with self.assertRaisesRegex(ValueError,"INVALID_TRAINING_CUTOFF"):
            fit(self.rows(),cutoff=self.cutoff+1,mode="V1-FULL")

    def test_bad_mode(self):
        with self.assertRaisesRegex(ValueError,"INVALID_FEATURE_MODE"):
            self.fitted("OTHER")

    def test_insufficient(self):
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_TRAINING"):
            self.fitted(rows=[self.row(0)])

    def test_bad_schema(self):
        r=self.row(0)
        r["features"].pop("body_fraction")
        with self.assertRaisesRegex(ValueError,"INVALID_FEATURE_ROW"):
            self.fitted(rows=[r]+self.rows()[1:])

    def test_nonfinite_transform(self):
        f=self.row(0)["features"]
        f["body_fraction"]=float("nan")
        with self.assertRaisesRegex(ValueError,"INVALID_FEATURE_ROW"):
            self.fitted().transform(f)

    def test_all_constant(self):
        rows=self.rows()
        for r in rows:
            r["features"]=dict.fromkeys(ALL_FEATURE_NAMES,0.0)
        p=self.fitted(rows=rows)
        self.assertEqual(p.names,())
        self.assertEqual(p.transform(rows[0]["features"]),())


if __name__=="__main__":
    unittest.main()
