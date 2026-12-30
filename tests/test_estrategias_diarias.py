import sys
import unittest
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
except ImportError:
    raise unittest.SkipTest("requiere numpy y pandas")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "investigacion_replay_20261230"))
import estrategias_diarias as ed

DIA = ed.DIA


def mercado(n=400, k=35, semilla=0, deriva=0.0):
    r = np.random.default_rng(semilla).normal(deriva, .03, (n, k))
    idx = np.arange(1, n + 1) * DIA
    c = pd.DataFrame(100 * np.exp(r.cumsum(axis=0)), idx, [f"A{i}" for i in range(k)])
    return {"close": c, "max": c * 1.01, "min": c * .99, "quote": c * 0 + 1e6 + np.arange(k), "fin": c * 0.0}


class Simulador(unittest.TestCase):
    def test_posicion_gana_desde_la_barra_siguiente(self):
        c = pd.DataFrame({"X": [100.0, 110.0, 121.0]}, [DIA, 2 * DIA, 3 * DIA])
        m = {"close": c, "fin": c * 0.0}
        s = pd.DataFrame({"X": [0.0, 1.0, 1.0]}, c.index)
        x, ops, _ = ed.cartera(s, c * 0 + 1, m)
        self.assertAlmostEqual(x.iloc[1], -ed.COSTE)  # no captura la subida previa
        self.assertAlmostEqual(x.iloc[2], 0.10)
        self.assertEqual(len(ops), 1)

    def test_largo_paga_financiacion(self):
        c = pd.DataFrame({"X": [100.0, 100.0]}, [DIA, 2 * DIA])
        m = {"close": c, "fin": pd.DataFrame({"X": [0.0, .001]}, c.index)}
        x, _, _ = ed.cartera(c * 0 + 1, c * 0 + 1, m)
        self.assertAlmostEqual(x.iloc[1], -.001, places=5)

    def test_par_retirado_cierra(self):
        c = pd.DataFrame({"X": [100.0, 100.0, np.nan, np.nan]}, np.arange(1, 5) * DIA)
        x, _, _ = ed.cartera(c.notna() * 1.0, c.fillna(1) * 0 + 1, {"close": c, "fin": c.fillna(0) * 0})
        self.assertEqual(x.iloc[3], 0.0)

    def test_sin_mirar_el_futuro(self):
        m = mercado()
        corto = {k: v.iloc[:300] for k, v in m.items()}
        for a, b in ((m, corto),):
            da, pa = ed.base(a, 1)
            db, pb = ed.base(b, 1)
            sa, sb = ed.senales_diarias(a, da) | ed.senales_4h(a), ed.senales_diarias(b, db) | ed.senales_4h(b)
            self.assertEqual(len(sa), 25)
            pd.testing.assert_frame_equal(pa.iloc[:300], pb)
            for k in sa:
                pd.testing.assert_frame_equal(sa[k].iloc[:300], sb[k], check_dtype=False)

    def test_azar_pierde_costes_y_tendencia_real_se_detecta(self):
        def sharpe(m):
            dentro, peso = ed.base(m, 1)
            x, _, _ = ed.cartera(ed.senales_diarias(m, dentro)["tendencia_30d"], peso, m)
            return ed.medir(ed.diario(x), 150 * DIA, 1500 * DIA)["sharpe"]
        self.assertLess(sharpe(mercado(1500)), .5)
        m = mercado(1500)
        fase = np.sign(np.sin(np.arange(1500) / 40))[:, None]
        r = np.random.default_rng(3).normal(0, .03, (1500, 35)) + .004 * fase
        c = pd.DataFrame(100 * np.exp(r.cumsum(axis=0)), m["close"].index, m["close"].columns)
        m |= {"close": c, "max": c * 1.01, "min": c * .99}
        self.assertGreater(sharpe(m), 1)


if __name__ == "__main__":
    unittest.main()
