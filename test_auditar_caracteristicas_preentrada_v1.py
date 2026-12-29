import unittest
from auditar_caracteristicas_preentrada_v1 import Census,features,AXES

def window():
    return [dict({"from":i*60},end=(i+1)*60,open=10.,close=10.,low=9.,high=11.) for i in range(24)]

class TestFeatures(unittest.TestCase):
    def test_neutral(self):
        f=features(window(),1440)
        self.assertEqual(f["scores"],dict.fromkeys(AXES,0))
        self.assertEqual(f["location"],"MIDPOINT")
    def test_prior_drift_not_final(self):
        h=window();h[19]["close"]=10.5;h[-1]["close"]=9.5
        f=features(h,1440)
        self.assertEqual(f["scores"]["prior_drift"],1)
        self.assertEqual(f["scores"]["recent_drift"],-1)
        self.assertEqual(f["scores"]["range_location"],1)
    def test_approach_reversal(self):
        h=window()
        for bar,c in zip(h[-5:],[10,10.2,10.4,10.6,10.1]):bar["close"]=c
        self.assertEqual(features(h,1440)["scores"]["approach_reversal"],-1)
        h[-1]["close"]=10.7
        self.assertEqual(features(h,1440)["scores"]["approach_reversal"],0)
    def test_outside_neutral(self):
        h=window();h[-1].update(close=12.,high=12.)
        f=features(h,1440);self.assertEqual(f["location"],"ABOVE")
        self.assertEqual(f["scores"]["range_location"],0)
    def test_target_overlap(self):
        with self.assertRaises(ValueError):features(window(),1380)
    def test_gap(self):
        h=window();h[4]["from"]+=60
        with self.assertRaises(ValueError):features(h,1440)
    def test_nonfinite(self):
        h=window();h[-1]["close"]=float("nan")
        with self.assertRaises(ValueError):features(h,1440)
    def test_labels_and_neutral_denominator(self):
        c=Census();f=features(window(),1440)
        for label in ("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED"):
            f["scores"]["last_body"]=1;c.add(f,label)
        x=c.report()["axes"]["last_body"]
        self.assertEqual((x["active"],x["aligned"],x["opposite"],x["flat"],x["unverified"]),(4,1,1,1,1))
        self.assertEqual(x["aligned_fraction"],.25)
        self.assertIsNone(c.report()["axes"]["prior_drift"]["aligned_fraction"])
    def test_reverse_direction(self):
        c=Census();f=features(window(),1440);f["scores"]["last_body"]=-1
        c.add(f,"DIRECTIONAL_MISMATCH")
        self.assertEqual(c.report()["axes"]["last_body"]["aligned"],1)
    def test_context_counts(self):
        c=Census();f=features(window(),1440);c.add(f,"FLAT")
        self.assertEqual(c.report()["context"]["location"]["MIDPOINT"]["FLAT"],1)

if __name__=="__main__":unittest.main()
