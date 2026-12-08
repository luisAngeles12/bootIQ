import unittest
from unittest.mock import patch
from dataclasses import FrozenInstanceError
import numpy as np
import modelos_probabilisticos_prospectivos as m
from variables_prospectivas import ALL_FEATURE_NAMES


class ProbabilityTests(unittest.TestCase):
    t=1800000000
    cutoff=t+600

    def row(self,i,outcome=None):
        f=dict.fromkeys(ALL_FEATURE_NAMES,0.0)
        f["body_fraction"]=i/10
        f["upper_wick_fraction"]=i/20
        f["signed_body_expansion"]=(i/10)**2
        return dict(asset="A",signal_ts=self.t+i*60,
                    maturity_ts=self.t+(i+1)*60,features=f,
                    outcome=outcome if outcome is not None else ("CALL" if i>=4 else "PUT"))

    def rows(self):
        return [self.row(i) for i in range(8)]

    def train(self,name="M6",rows=None):
        return m.train(self.rows() if rows is None else rows,cutoff=self.cutoff,name=name)

    def test_sigmoid(self):
        self.assertEqual(float(m.sigmoid(0)),.5)
        self.assertEqual(float(m.sigmoid(-1000)),0)
        self.assertEqual(float(m.sigmoid(1000)),1)

    def test_prior(self):
        p=self.train("M5",[self.row(0,"CALL"),self.row(1,"CALL"),self.row(2,"PUT")])
        self.assertAlmostEqual(p.predict_call(self.row(3)["features"]),.6)

    def test_all_models(self):
        for name in m.MODELS:
            with self.subTest(name=name):
                p=self.train(name)
                self.assertEqual(p.training_count,8)
                self.assertTrue(0<p.predict_call(self.row(2)["features"])<1)
                self.assertLessEqual(p.gradient_norm,m.TOL)

    def test_learning_direction(self):
        for name in ("M6","M7","M8"):
            p=self.train(name)
            self.assertGreater(p.predict_call(self.row(7)["features"]),
                               p.predict_call(self.row(0)["features"]))

    def test_modes(self):
        for name,mode in m.MODES.items():
            self.assertEqual(self.train(name).preprocessor.mode,mode)

    def test_future_ignored(self):
        for name in m.MODELS:
            self.assertEqual(self.train(name),self.train(name,self.rows()+[self.row(9,"PUT"),self.row(10,"CALL")]))

    def test_flat_missing_excluded(self):
        p=self.train("M5",self.rows()+[self.row(8,"FLAT")])
        self.assertEqual(p.training_count,8)
        p=self.train("M6",self.rows()+[self.row(8,"MISSING")])
        self.assertEqual(p.training_count,8)

    def test_repeatability(self):
        self.assertEqual(self.train("M7"),self.train("M7",self.rows()[::-1]))

    def test_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            self.train().cutoff=0

    def test_single_class(self):
        rows=[self.row(i,"CALL") for i in range(4)]
        self.assertAlmostEqual(self.train("M5",rows).prior_call,5/6)
        with self.assertRaisesRegex(ValueError,"TRAINING_SINGLE_CLASS"):
            self.train("M6",rows)

    def test_insufficient(self):
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_TRAINING"):
            self.train(rows=[self.row(0)])

    def test_bad_model(self):
        with self.assertRaisesRegex(ValueError,"INVALID_MODEL"):
            self.train("OTHER")

    def test_bad_prediction_schema(self):
        with self.assertRaisesRegex(ValueError,"INVALID_FEATURE_ROW"):
            self.train().predict_call({})

    def test_intercept_only(self):
        rows=self.rows()
        for r in rows:
            r["features"]=dict.fromkeys(ALL_FEATURE_NAMES,0.0)
        p=self.train(rows=rows)
        self.assertEqual(p.preprocessor.names,())
        self.assertAlmostEqual(p.predict_call(rows[0]["features"]),.5)

    def test_objective_penalty_excludes_intercept(self):
        x=np.zeros((2,2))
        y=np.array([0.,1.])
        self.assertAlmostEqual(m.objective(x,y,np.array([3.,0.])),np.log(2))
        self.assertAlmostEqual(m.objective(x,y,np.array([0.,2.])),np.log(2)+2*m.L2)

    def test_optimizer_improves_objective(self):
        x=np.array([[1.,-1.],[1.,1.]])
        y=np.array([0.,1.])
        w,it,norm=m.logistic(x,y)
        self.assertLess(m.objective(x,y,np.array(w)),m.objective(x,y,np.zeros(2)))
        self.assertLessEqual(norm,m.TOL)
        self.assertGreater(it,0)

    def test_nonconvergence_rejected(self):
        with patch.object(m,"MAX_ITER",0):
            with self.assertRaisesRegex(ValueError,"OPTIMIZER_NOT_CONVERGED"):
                self.train()


if __name__=="__main__":
    unittest.main()
