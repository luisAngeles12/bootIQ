import unittest
from estrategia_rechazo_mecha_v4 import rechazo_mecha_v4
from tests.test_estrategia_rechazo_mecha_v1 import fixture

def estructura():
    v=fixture()
    v[16]["high"]=101.5
    v[17]["high"]=101.75
    v[18]["high"]=101.5
    v[19]["high"]=101.5
    v[-1].update(close=101.875,high=101.95)
    return v

class RechazoV4Tests(unittest.TestCase):
    def test_pivote_alcista(self):
        r=rechazo_mecha_v4(estructura())
        self.assertEqual(r["direccion"],"call")
        self.assertEqual(r["evidencia"]["pivote_from"],17*60)
        self.assertFalse(r["operable"])
    def test_simetria(self):
        v=[dict(x,open=202-x["open"],close=202-x["close"],
                high=202-x["low"],low=202-x["high"]) for x in estructura()]
        self.assertEqual(rechazo_mecha_v4(v)["direccion"],"put")
    def test_sin_pivote(self):
        self.assertEqual(rechazo_mecha_v4(fixture())["razon"],"SIN_PIVOTE_INTERNO_CONFIRMADO")
    def test_recuperacion_incompleta(self):
        v=estructura()
        v[-1]["close"]=101.5
        self.assertEqual(rechazo_mecha_v4(v)["razon"],"ESTRUCTURA_INTERNA_NO_RECUPERADA")
    def test_hueco(self):
        v=estructura()
        v[-1]["from"]+=60
        v[-1]["end"]+=60
        self.assertEqual(rechazo_mecha_v4(v)["razon"],"HUECO_TEMPORAL")
