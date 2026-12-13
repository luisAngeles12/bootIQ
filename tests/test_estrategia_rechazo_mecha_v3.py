import unittest
from estrategia_rechazo_mecha_v3 import rechazo_mecha_v3
from tests.test_estrategia_rechazo_mecha_v1 import fixture

class RechazoV3Tests(unittest.TestCase):
    def test_soporte(self):
        r=rechazo_mecha_v3(fixture())
        self.assertEqual(r["direccion"],"call")
        self.assertFalse(r["operable"])
        self.assertGreater(r["evidencia"]["mecha_rechazo"],r["evidencia"]["cuerpo"])
    def test_resistencia(self):
        v=[dict(x,open=202-x["open"],close=202-x["close"],
                high=202-x["low"],low=202-x["high"]) for x in fixture()]
        self.assertEqual(rechazo_mecha_v3(v)["direccion"],"put")
    def test_cuerpo_dominante(self):
        v=fixture()
        v[-2].update(open=100.5,close=100.0625,low=99.9375)
        r=rechazo_mecha_v3(v)
        self.assertIsNone(r["direccion"])
        self.assertEqual(r["razon"],"MECHA_NO_DOMINA_CUERPO")
    def test_hereda_hueco(self):
        v=fixture()
        v[-1]["from"]+=60
        v[-1]["end"]+=60
        self.assertEqual(rechazo_mecha_v3(v)["razon"],"HUECO_TEMPORAL")
