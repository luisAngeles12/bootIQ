import unittest
from estrategia_pullback_ema_estructural_v1 import ema_causal, pullback_ema_estructural

def bar(i,o,c,l,h):
    return {"from":60*i,"end":60*(i+1),"open":o,"close":c,"low":l,"high":h}

def fixture():
    # Slow rising trend; EMA21 near 105.9 after 129 observations.
    v=[bar(i,100+i*.05,100+i*.05,99.8+i*.05,100.2+i*.05) for i in range(130)]
    e=ema_causal([b["close"] for b in v],21)
    v += [bar(130,e+.2,e+.05,e-.1,e+.25),
          bar(131,e+.1,e+.35,e+.02,e+.4)]
    return v

class PullbackTests(unittest.TestCase):
    def test_ema(self):
        self.assertAlmostEqual(ema_causal([1,2,3],3),2.25)
    def test_call(self):
        r=pullback_ema_estructural(fixture())
        self.assertEqual(r["direccion"],"call")
        self.assertFalse(r["operable"])
    def test_put(self):
        v=[dict(x,open=220-x["open"],close=220-x["close"],
                high=220-x["low"],low=220-x["high"]) for x in fixture()]
        self.assertEqual(pullback_ema_estructural(v)["direccion"],"put")
    def test_no_recovery(self):
        v=fixture()
        v[-1]["close"]=v[-2]["close"]
        self.assertIsNone(pullback_ema_estructural(v)["direccion"])
    def test_hueco(self):
        v=fixture()
        v[-1]["from"]+=60
        v[-1]["end"]+=60
        self.assertEqual(pullback_ema_estructural(v)["razon"],"HUECO_TEMPORAL")
    def test_warmup(self):
        self.assertEqual(pullback_ema_estructural(fixture()[-24:])["razon"],"SIN_DATOS")
    def test_chaos(self):
        v=fixture()
        v[-1]["high"]+=10
        self.assertEqual(pullback_ema_estructural(v)["razon"],"VETO_ACTUAL")
