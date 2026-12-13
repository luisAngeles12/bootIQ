import unittest
from geometria_rechazo_ohlc import geometria

class GeometriaTests(unittest.TestCase):
    def test_call(self):
        self.assertEqual(geometria(dict(open=12,close=13,high=14,low=8),10,"call"),
                         dict(cuerpo=1,mecha_rechazo=4,mecha_opuesta=1,penetracion=2,recorrido=6))
    def test_put_reflejado(self):
        a=geometria(dict(open=12,close=13,high=14,low=8),10,"call")
        b=geometria(dict(open=18,close=17,high=22,low=16),20,"put")
        self.assertEqual(a,b)
    def test_sin_penetracion(self):
        self.assertEqual(geometria(dict(open=12,close=13,high=14,low=11),10,"call")["penetracion"],0)
    def test_doji(self):
        self.assertEqual(geometria(dict(open=12,close=12,high=14,low=8),10,"call")["cuerpo"],0)
    def test_invalidos(self):
        for v,d in [(dict(open=12,close=13,high=11,low=8),"call"),
                    (dict(open=12,close=float("nan"),high=14,low=8),"call"),
                    (dict(open=12,close=13,high=14,low=8),"otro")]:
            with self.assertRaises(ValueError):
                geometria(v,10,d)
