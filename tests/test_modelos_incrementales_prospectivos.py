import unittest
import json
import modelos_incrementales_prospectivos as m

class IncrementalTests(unittest.TestCase):
    def row(self,t=60,v=0.,outcome="CALL",asset="A"):
        return dict(asset=asset,signal_ts=t,maturity_ts=t+60,outcome=outcome,
            features={k:float(v) for k in m.BASE},
            context=dict(trend="LATERAL",volatility="NORMAL"),patterns={})

    def training(self):
        return [self.row(60,0,"PUT"),self.row(120,1,"CALL"),
                self.row(180,2,"CALL"),self.row(240,-1,"PUT")]

    def test_schemas(self):
        self.assertEqual([len(m.SCHEMAS[k]) for k in m.MODELS],[0,0,40,52,44,56])
        self.assertEqual(len(set(m.SCHEMAS["I5"])),56)

    def test_encoding(self):
        r=self.row()
        r["patterns"]={"REJECTION_CONFIRM":"CALL"}
        f=m.encode(r)
        self.assertEqual(sum(f[k] for k in m.CONTEXT),1)
        self.assertEqual(sum(f[k] for k in m.PATTERN),1)

    def test_direction_not_duplicated(self):
        r=self.row()
        r["patterns"]={"REJECTION_CONFIRM":"CALL"}
        a=m.encode(r)
        r["patterns"]["REJECTION_CONFIRM"]="PUT"
        self.assertEqual(a,m.encode(r))

    def test_invalid_context(self):
        r=self.row()
        r["context"]["trend"]="UNKNOWN"
        with self.assertRaisesRegex(ValueError,"INVALID_CONTEXT"):
            m.encode(r)

    def test_invalid_pattern(self):
        r=self.row()
        r["patterns"]["UNKNOWN"]="CALL"
        with self.assertRaisesRegex(ValueError,"INVALID_PATTERN"):
            m.encode(r)

    def test_reference(self):
        rows=self.training()+[self.row(300,1)]
        self.assertEqual(m.fit(rows,cutoff=600,name="I0").predict(self.row()),.5)
        self.assertAlmostEqual(m.fit(rows,cutoff=600,name="I1").predict(self.row()),4/7)

    def test_boundary(self):
        with self.assertRaisesRegex(ValueError,"INVALID_TRAINING_ROW"):
            m.fit(self.training()+[self.row(540)],cutoff=600,name="I2")

    def test_nonbinary(self):
        with self.assertRaisesRegex(ValueError,"INVALID_TRAINING_ROW"):
            m.fit(self.training()+[self.row(300,outcome="FLAT")],cutoff=600,name="I2")

    def test_duplicate(self):
        rows=self.training()
        with self.assertRaisesRegex(ValueError,"DUPLICATE_TRAINING_ROW"):
            m.fit(rows+[rows[0]],cutoff=600,name="I2")

    def test_constant_removal(self):
        model=m.fit(self.training(),cutoff=600,name="I5")
        self.assertEqual(model.names,m.BASE)
        self.assertLessEqual(model.gradient_norm,1e-7)

    def test_component_isolation(self):
        r=self.row(v=1.)
        model=m.fit(self.training(),cutoff=600,name="I2")
        a=model.predict(r)
        r["context"]["trend"]="TREND_UP"
        r["patterns"]["REJECTION_CONFIRM"]="PUT"
        self.assertEqual(a,model.predict(r))

    def test_context_columns(self):
        rows=self.training()
        rows[0]["context"]["trend"]="TREND_UP"
        rows[0]["patterns"]["REJECTION_CONFIRM"]="PUT"
        for name in ("I2","I3","I4","I5"):
            model=m.fit(rows,cutoff=600,name=name)
            self.assertEqual(any(k in m.CONTEXT for k in model.names),name in ("I3","I5"))
            self.assertEqual(any(k in m.PATTERN for k in model.names),name in ("I4","I5"))

    def test_no_training_window(self):
        r=m.run([self.row(86400)],start=0,end=172800)
        self.assertEqual(r["folds"][0]["status"],"NO_TRAINING")
        self.assertEqual(r["predictions"],[])

    def test_matched_predictions(self):
        r=m.run(self.training()+[self.row(86400)],start=0,end=172800)
        self.assertEqual(len(r["predictions"]),1)
        self.assertEqual(set(r["predictions"][0]["probabilities"]),set(m.MODELS))
        self.assertEqual(r["predictions"][0]["outcome"],"CALL")
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        json.dumps(r,allow_nan=False)

    def test_prediction_label_invariance(self):
        rows=self.training()
        a=m.run(rows+[self.row(86400,outcome="CALL")],start=0,end=172800)
        b=m.run(rows+[self.row(86400,outcome="PUT")],start=0,end=172800)
        self.assertEqual(a["predictions"][0]["probabilities"],b["predictions"][0]["probabilities"])

if __name__=="__main__":
    unittest.main()
