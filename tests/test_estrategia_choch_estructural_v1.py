import unittest
from estrategia_choch_estructural_v1 import choch_estructural, detectar_cambio_estructura_choch

def fixture():
    v=[]
    for i in range(30):
        p=110-i*.2
        v.append({"from":60*i,"end":60*(i+1),"open":p,"close":p-.05,"low":p-.4,"high":p+.4})
    v.append({"from":1800,"end":1860,"open":105.9,"close":106.8,"low":105.8,"high":106.9})
    return v

def reflect(v):
    return [dict(b,open=220-b["open"],close=220-b["close"],high=220-b["low"],low=220-b["high"]) for b in v]

class ChochTests(unittest.TestCase):
    def test_call(self):
        r=choch_estructural(fixture())
        self.assertEqual(r["direccion"],"call")
        self.assertFalse(r["operable"])
    def test_put(self):
        self.assertEqual(choch_estructural(reflect(fixture()))["direccion"],"put")
    def test_continuation(self):
        v=reflect(fixture())[:-1]
        p=v[-1]["high"]
        v.append(dict(from_=1800, end=1860,open=p-.1,close=p+.5,high=p+.6,low=p-.2))
        v[-1]["from"]=v[-1].pop("from_")
        h,l,c,o=([b[k] for b in v] for k in ("high","low","close","open"))
        self.assertEqual(detectar_cambio_estructura_choch(h,l,c,o)[0],1)
        self.assertEqual(choch_estructural(v)["razon"],"SIN_ESTRUCTURA_CONTRARIA_PREVIA")
    def test_gap(self):
        v=fixture()
        v[-1]["from"]+=60
        v[-1]["end"]+=60
        self.assertEqual(choch_estructural(v)["razon"],"HUECO_TEMPORAL")
    def test_chaos(self):
        v=fixture()
        v[-1]["high"]+=10
        self.assertEqual(choch_estructural(v)["razon"],"VETO_ACTUAL")
    def test_no_break(self):
        v=fixture()
        v[-1]["close"]=106.0
        self.assertIsNone(choch_estructural(v)["direccion"])
