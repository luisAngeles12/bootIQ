import unittest
from estrategia_rechazo_mecha_v1 import rechazo_mecha

def bar(i,o=101,c=101,l=100,h=102):
    return {"from":60*i,"end":60*(i+1),"open":o,"close":c,"low":l,"high":h}

def fixture():
    return [bar(i) for i in range(20)]+[
        bar(20,100.4,100.5,99.7,100.6),
        bar(21,100.5,101,100.4,101.1)]

class RechazoMechaTests(unittest.TestCase):
    def test_soporte(self):
        r=rechazo_mecha(fixture())
        self.assertEqual(r["direccion"],"call")
        self.assertFalse(r["operable"])
    def test_resistencia_simetrica(self):
        v=[dict(x,open=202-x["open"],close=202-x["close"],
                high=202-x["low"],low=202-x["high"]) for x in fixture()]
        self.assertEqual(rechazo_mecha(v)["direccion"],"put")
    def test_cierre_fuera_no_es_mecha(self):
        v=fixture()
        v[-2]["close"]=99.8
        self.assertIsNone(rechazo_mecha(v)["direccion"])
    def test_confirmacion_debil(self):
        v=fixture()
        v[-1]["close"]=100.55
        self.assertIsNone(rechazo_mecha(v)["direccion"])
    def test_hueco(self):
        v=fixture()
        v[-1]["from"]+=60
        v[-1]["end"]+=60
        self.assertEqual(rechazo_mecha(v)["razon"],"HUECO_TEMPORAL")
    def test_barrido_ambiguo(self):
        v=fixture()
        v[-2]["high"]=102.1
        self.assertEqual(rechazo_mecha(v)["razon"],"BARRIDO_AMBIGUO")
