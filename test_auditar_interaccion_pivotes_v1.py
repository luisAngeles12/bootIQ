import unittest
from auditar_interaccion_pivotes_v1 import bracket,detect,REJECTION,CONTINUATION
from unittest.mock import patch

def bars():
    h=[dict({"from":i*60},end=(i+1)*60,open=10.,close=10.,low=9.5,high=10.5) for i in range(24)]
    h[3]["low"]=8.;h[4]["high"]=12.
    h[10]["low"]=9.;h[11]["high"]=11.
    return h
class TestPivot(unittest.TestCase):
    def test_closest_prior(self):
        self.assertEqual(bracket(bars()[:22]),(9.,11.))
    def test_last_prior_not_confirmed(self):
        h=bars();h[21]["low"]=9.4
        self.assertEqual(bracket(h[:22]),(9.,11.))
    @patch("auditar_interaccion_pivotes_v1.diagnosticar_contexto",return_value={"estado":"MIXTO"})
    def test_rejection(self,_):
        h=bars();h[-2].update(low=8.9,open=9.5,close=9.1,high=9.6)
        h[-1].update(low=9.05,open=9.1,close=9.7,high=9.8)
        self.assertEqual(detect(h),(REJECTION,"call","MIXTO"))
    @patch("auditar_interaccion_pivotes_v1.diagnosticar_contexto",return_value={"estado":"MIXTO"})
    def test_continuation(self,_):
        h=bars();h[-2].update(low=8.5,open=9.5,close=8.8,high=9.6)
        h[-1].update(low=8.4,open=8.8,close=8.5,high=9.)
        self.assertEqual(detect(h),(CONTINUATION,"put","MIXTO"))
    @patch("auditar_interaccion_pivotes_v1.diagnosticar_contexto",return_value={"estado":"MIXTO"})
    def test_sweep_both_veto(self,_):
        h=bars();h[-2].update(low=8.5,high=11.2)
        self.assertIsNone(detect(h))
    @patch("auditar_interaccion_pivotes_v1.diagnosticar_contexto",return_value={"estado":"MIXTO"})
    def test_level_tie(self,_):
        h=bars();h[-2].update(low=8.9,open=9.5,close=9.1,high=9.6)
        h[-1].update(low=8.9,open=9.1,close=9.,high=9.8)
        self.assertIsNone(detect(h))
    def test_gap(self):
        h=bars();h[5]["from"]+=60
        self.assertIsNone(detect(h))
    def test_short(self):
        self.assertIsNone(detect(bars()[:-1]))
if __name__=="__main__":unittest.main()
