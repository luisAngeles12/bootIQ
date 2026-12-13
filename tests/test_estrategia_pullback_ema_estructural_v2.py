import unittest
from estrategia_pullback_ema_estructural_v2 import pullback_ema_v2
from estrategia_pullback_ema_estructural_v1 import ema_causal
from tests.test_estrategia_pullback_ema_estructural_v1 import bar, fixture

def multiple():
    v=fixture()[:-2]
    e=ema_causal([x["close"] for x in v],21)
    return v+[bar(130,e+.4,e+.25,e+.2,e+.45),
              bar(131,e+.25,e+.05,e-.1,e+.3),
              bar(132,e+.1,e+.4,e+.02,e+.45)]

class PullbackV2Tests(unittest.TestCase):
    def test_single(self):
        self.assertEqual(pullback_ema_v2(fixture())["direccion"],"call")
    def test_multiple(self):
        r=pullback_ema_v2(multiple())
        self.assertEqual(r["direccion"],"call")
        self.assertEqual(r["evidencia"]["duracion_velas"],2)
        self.assertFalse(r["operable"])
    def test_reflected(self):
        v=[dict(x,open=220-x["open"],close=220-x["close"],
                high=220-x["low"],low=220-x["high"]) for x in multiple()]
        self.assertEqual(pullback_ema_v2(v)["direccion"],"put")
    def test_invalidated(self):
        v=multiple()
        e=ema_causal([x["close"] for x in v[:-3]],21)
        v[-2]["close"]=e-.05
        self.assertIsNone(pullback_ema_v2(v)["direccion"])
    def test_gap(self):
        v=multiple()
        v[-1]["from"]+=60
        v[-1]["end"]+=60
        self.assertEqual(pullback_ema_v2(v)["razon"],"HUECO_TEMPORAL")
    def test_chaos(self):
        v=multiple()
        v[-1]["high"]+=10
        self.assertEqual(pullback_ema_v2(v)["razon"],"VETO_ACTUAL")
