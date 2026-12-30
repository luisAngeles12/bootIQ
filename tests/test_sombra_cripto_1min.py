import ast
import sys
import unittest
from pathlib import Path
from unittest import mock

try:
    import joblib
    import numpy as np
    import pandas as pd
    import sklearn  # noqa: F401
except ImportError:
    raise unittest.SkipTest("requiere numpy, pandas, scikit-learn y joblib")

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import revisar_activos_1min_practice as rev
import sombra_cripto_1min as sc


def mercado(n):
    rng, partes = np.random.default_rng(0), []
    for a in sc.PARES:
        c = 100 * np.exp(rng.normal(0, 1e-3, n).cumsum())
        o = np.r_[100, c[:-1]]
        vol = rng.uniform(1, 2, n)
        partes.append(pd.DataFrame({"activo": a, "from": np.arange(n) * 60, "open": o, "close": c, "max": np.maximum(o, c) * 1.0002,
                                    "min": np.minimum(o, c) * .9998, "volume": vol, "taker": vol * rng.uniform(.2, .8, n)}))
    return pd.concat(partes, ignore_index=True)


class Sombra(unittest.TestCase):
    def test_ventana_viva_igual_que_historico(self):
        paquete = joblib.load(RAIZ / "modelos_experimentales" / "cripto_1min_v1.joblib")
        v = mercado(600)
        largo, corto = sc.probabilidades(v, paquete), sc.probabilidades(v[v["from"] >= (600 - 129) * 60], paquete)
        for k in sc.OPERA:
            self.assertAlmostEqual(largo[k], corto[k], places=3)

    def test_elegir(self):
        self.assertIsNone(sc.elegir({"BTCUSDT": .55, "ETHUSDT": .45}))
        self.assertEqual(sc.elegir({"BTCUSDT": .57, "ETHUSDT": .40})[:2], ("ETHUSDT", "put"))

    def test_resumen(self):
        self.assertIn("en ganancia 1", sc.resumen(["GANA"] * 11 + ["PIERDE"] * 9, .85))
        self.assertIn("MUESTRA INSUFICIENTE", sc.resumen(["GANA"] * 20, .85))
        self.assertIn("| NO SUPERA", sc.resumen(["GANA"] * 280 + ["PIERDE"] * 220, .85))
        self.assertIn("| SUPERA", sc.resumen(["GANA"] * 300 + ["PIERDE"] * 200, .85))

    def test_vela_abierta_no_se_usa_y_hueco_falla(self):
        k = lambda t: [t * 1000, "1", "1", "1", "1", "1", 0, "0", 0, "1"]
        with mock.patch.object(sc, "pedir", return_value=[k(60 * i) for i in range(130)]):
            self.assertEqual(sc.velas("BTCUSDT", 128 * 60)["from"].max(), 128 * 60)
        with mock.patch.object(sc, "pedir", return_value=[k(60 * i) for i in range(130) if i != 50]):
            self.assertRaises(ValueError, sc.velas, "BTCUSDT", 129 * 60)

    def test_sin_ordenes_ni_broker(self):
        for f in ("sombra_cripto_1min.py", "revisar_activos_1min_practice.py"):
            arbol = ast.parse((RAIZ / f).read_text(encoding="utf8"))
            usados = {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
            self.assertFalse({x for x in usados if x.startswith("buy") or x == "change_balance"}, f)

    def test_catalogo_excluye_otc_y_cerrados(self):
        x = lambda n, e=True: {"name": "front." + n, "enabled": e, "is_suspended": False, "option": {"profit": {"commission": 15}}}
        init = {"turbo": {"actives": {"1": x("BTCUSD"), "2": x("BTCUSD-OTC"), "3": x("ETHUSD", False)}}, "otro": 1}
        self.assertEqual(rev.catalogo(init), [("turbo", "BTCUSD", 85)])
        s = {i: float(i % 7) for i in range(80)}
        self.assertAlmostEqual(rev.correlacion(s, s), 1)


if __name__ == "__main__":
    unittest.main()
