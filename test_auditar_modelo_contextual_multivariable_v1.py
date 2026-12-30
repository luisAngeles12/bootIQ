import unittest
from auditar_modelo_contextual_multivariable_v1 import feature_vector,NAMES,partition,CUT1,CUT2,PURGE,prediction,evaluate
def bars():
    return [dict({"from":60*(i+1)},end=60*(i+2),open=10+i/100,close=10.01+i/100,low=9.99+i/100,high=10.02+i/100) for i in range(24)]
class TestContext(unittest.TestCase):
    def test_schema(self):self.assertEqual(len(feature_vector(bars(),1500)),len(NAMES))
    def test_no_target(self):
        with self.assertRaises(ValueError):feature_vector(bars(),1440)
    def test_price_scale(self):
        h=bars();h2=[dict(b,**{k:b[k]*10 for k in ("open","close","high","low")}) for b in h]
        for a,b in zip(feature_vector(h,1500),feature_vector(h2,1500)):self.assertAlmostEqual(a,b,places=9)
    def test_flat(self):
        h=[dict(b,open=10,close=10,high=10,low=10) for b in bars()];self.assertIsNone(feature_vector(h,1500))
    def test_purge(self):
        self.assertEqual([partition(t) for t in (CUT1-60,CUT1,CUT1+PURGE,CUT2,CUT2+PURGE)],["TRAIN","PURGED","LATER_1","PURGED","LATER_2"])
    def test_prediction(self):
        self.assertIsNone(prediction([.3,.4,.3]));self.assertEqual(prediction([.6,.1,.3]),("put",.6))
    def test_collisions_and_flat(self):
        r=[dict(asset=a,minute=t,label=l) for a,t,l in [("a",60,"DIRECTIONAL_MATCH"),("b",60,"DIRECTIONAL_MATCH"),("a",120,"FLAT")]]
        d=evaluate(r,[[.1,.1,.8]]*3,3);self.assertEqual(d["unique"]["candidates"],1);self.assertEqual(d["unique"]["FLAT"],1)
    def test_threshold(self):
        r=[dict(asset="a",minute=60,label="DIRECTIONAL_MATCH")]
        self.assertEqual(evaluate(r,[[.39,.02,.59]],1)["unique"]["candidates"],0)
if __name__=="__main__":unittest.main()
