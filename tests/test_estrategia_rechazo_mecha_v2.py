import unittest

from estrategia_rechazo_mecha_v2 import rechazo_mecha_v2


def bar(i, o=101.0, c=101.0, l=100.0, h=102.0):
    return {"from": 60 * i, "end": 60 * (i + 1),
            "open": o, "close": c, "low": l, "high": h}


def fixture_soporte():
    contexto = []
    for i in range(20):
        if i in (3, 9, 15):
            contexto.append(bar(i, 100.7, 100.8, 100.0, 101.2))
        else:
            contexto.append(bar(i, 100.8, 101.0, 100.4, 101.6))
    barrido = bar(20, 100.4, 100.5, 99.55, 100.7)
    confirmacion = bar(21, 100.6, 101.45, 100.1, 101.7)
    return contexto + [barrido, confirmacion]


class RechazoMechaV2Tests(unittest.TestCase):
    def test_soporte_estructural(self):
        r = rechazo_mecha_v2(fixture_soporte())
        self.assertEqual(r["direccion"], "call")
        self.assertFalse(r["operable"])
        self.assertIn("evidencia", r)

    def test_resistencia_simetrica(self):
        v = fixture_soporte()
        reflejado = [
            dict(x, open=202.0-x["open"], close=202.0-x["close"],
                 high=202.0-x["low"], low=202.0-x["high"])
            for x in v
        ]
        r = rechazo_mecha_v2(reflejado)
        self.assertEqual(r["direccion"], "put")

    def test_sin_calidad_de_soporte(self):
        v = fixture_soporte()
        v[:20] = [bar(i, 100.8, 101.0, 100.4 if i else 100.0, 101.6)
                  for i in range(20)]
        v[-1]["low"] = 100.45
        v[-2]["high"] = 101.4
        v[-1]["close"] = 101.55
        r = rechazo_mecha_v2(v)
        self.assertIsNone(r["direccion"])
        self.assertEqual(r["razon"], "CALIDAD_SOPORTE_INSUFICIENTE")

    def test_mecha_insuficiente(self):
        v = fixture_soporte()
        v[-2]["low"] = 99.95
        r = rechazo_mecha_v2(v)
        self.assertIsNone(r["direccion"])
        self.assertIn(r["razon"], ("PENETRACION_INSUFICIENTE", "AGOTAMIENTO_MECHA_DEBIL"))

    def test_recuperacion_que_no_cruza_medio(self):
        v = fixture_soporte()
        v[-1]["close"] = 100.75
        r = rechazo_mecha_v2(v)
        self.assertIsNone(r["direccion"])
        self.assertIn(r["razon"], ("RECUPERACION_ESTRUCTURAL_DEBIL",
                                   "CONFIRMACION_NO_CRUZA_MEDIO"))

    def test_hueco_temporal(self):
        v = fixture_soporte()
        v[-1]["from"] += 60
        v[-1]["end"] += 60
        r = rechazo_mecha_v2(v)
        self.assertEqual(r["razon"], "HUECO_TEMPORAL")

    def test_veto_actual(self):
        v = fixture_soporte()
        v[-2]["high"] = 104.0
        r = rechazo_mecha_v2(v)
        self.assertIsNone(r["direccion"])


if __name__ == "__main__":
    unittest.main()
