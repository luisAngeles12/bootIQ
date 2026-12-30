import ast
import json
import sys
import time
import types
import unittest
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
except ImportError:
    raise unittest.SkipTest("requiere numpy y pandas")

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import probar_eurgbp_iq_practice as p


class Eurgbp(unittest.TestCase):
    def setUp(self):
        n = 4000
        self.t = p.NUEVO + 60 * np.arange(n) + 86400 * 2
        self.c = pd.DataFrame(np.random.default_rng(0).normal(0, 1e-4, (n, 3)).cumsum(axis=0), index=self.t, columns=p.SERIES)
        self.modelo = json.loads((RAIZ / "modelos_experimentales" / "eurgbp_5min_v1.json").read_text(encoding="utf8"))

    def test_senales_sin_futuro(self):
        a, b = p.senales(self.t, self.c, self.modelo), p.senales(self.t[:3000], self.c[:3000], self.modelo)
        for k in a:
            np.testing.assert_array_equal(a[k][:3000], b[k])

    def test_arboles(self):
        hoja = {"hoja": [0, 1, 1], "valor": [0, -1.0, 1.0], "variable": [0, 0, 0], "corte": [0.5, 0, 0], "falta_izq": [1, 0, 0], "izq": [1, 0, 0], "der": [2, 0, 0]}
        r = p.probabilidad({"base": 0.0, "arboles": [hoja]}, np.array([[0.], [1.], [np.nan]], "float32"))
        np.testing.assert_allclose(r[:2], [1 / (1 + np.e), np.e / (1 + np.e)])
        self.assertTrue(np.isnan(r[2]))

    def test_descarga_hacia_atras_con_hueco_y_fallo(self):
        ahora = int(time.time()) // 60 * 60
        todas = [x for x in range(ahora - 60 * 3000, ahora + 60, 60) if not ahora - 60 * 2000 < x < ahora - 60 * 1200]
        llamadas = []
        def velas(nombre, tam, cuantas, fin):
            llamadas.append(fin)
            if len(llamadas) == 2:
                return None
            return [{"from": x, "open": 1, "close": 1} for x in todas if x <= fin][-cuantas:]
        original, p.time.sleep = p.time.sleep, lambda s: None
        try:
            estado = types.SimpleNamespace(Iq=types.SimpleNamespace(get_candles=velas, check_connect=lambda: True))
            v = p.descargar(None, estado, "X", ahora - 60 * 2900)
        finally:
            p.time.sleep = original
        self.assertNotIn(ahora, v.index)
        self.assertTrue({x for x in todas if ahora - 60 * 2900 <= x < ahora} <= set(v.index))

    def test_no_hay_ordenes(self):
        arbol = ast.parse((RAIZ / "probar_eurgbp_iq_practice.py").read_text(encoding="utf8"))
        usados = {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
        self.assertFalse({x for x in usados if x.startswith(("buy", "place", "sell", "change_balance"))})


if __name__ == "__main__":
    unittest.main()
