import sys
import unittest
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
    import scipy  # noqa: F401
    import sklearn  # noqa: F401
except ImportError:
    raise unittest.SkipTest("requiere numpy, pandas, scipy y scikit-learn")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "investigacion_replay_20261230"))
import minuto_binario as mb


def velas(n=3000, rho=0.0, semilla=1, activos=("A", "B")):
    rng, partes = np.random.default_rng(semilla), []
    for a in activos:
        r = rng.normal(0, 1e-3, n)
        for i in range(1, n):
            r[i] += rho * r[i - 1]
        c = 100 * np.exp(r.cumsum())
        o = np.r_[100, c[:-1]]
        partes.append(pd.DataFrame({"activo": a, "from": np.arange(n) * 60, "open": o, "close": c,
                                    "max": np.maximum(o, c) * 1.0001, "min": np.minimum(o, c) * .9999,
                                    "volume": rng.uniform(1, 2, n)}))
    return pd.concat(partes, ignore_index=True)


class Minuto(unittest.TestCase):
    def test_etiqueta_es_la_vela_siguiente_y_respeta_huecos(self):
        v = velas(10, activos=("A",)).drop(index=5)
        p = mb.preparar(v)
        self.assertEqual(p.loc[0, "y"], np.sign(v["close"].iloc[1] - v["open"].iloc[1]))
        self.assertTrue(np.isnan(p.loc[4, "y"]))
        self.assertTrue(np.isnan(p.iloc[-1]["y"]))

    def test_senales_no_miran_el_futuro(self):
        v = velas(600)
        a, b = mb.preparar(v), mb.preparar(v[v["from"] < 400 * 60])
        q = a["from"] < 400 * 60
        for k, x in mb.reglas(a).items():
            np.testing.assert_array_equal(x[q].values, mb.reglas(b)[k].values, err_msg=k)
        np.testing.assert_allclose(mb.variables(a)[q].values, mb.variables(b).values, rtol=1e-3, atol=1e-3)

    def test_sesion_y_pago(self):
        v = pd.DataFrame({"from": np.arange(20) * 60, "y": [1.0] * 11 + [-1.0] * 9})
        m = mb.medir(v, pd.Series(1, index=v.index), 0, 10 ** 6)
        self.assertAlmostEqual(m["media"], 11 * .85 - 9)
        self.assertAlmostEqual(m["wr"], 55)
        self.assertEqual(m["positivas"], 100)
        v["y"] = [1.0] * 10 + [-1.0] * 10
        self.assertEqual(mb.medir(v, pd.Series(1, index=v.index), 0, 10 ** 6)["positivas"], 0)

    def test_control_azar_y_ventaja(self):
        for rho, alto in ((0.0, False), (0.25, True)):
            v = mb.preparar(velas(40000, rho))
            m = mb.medir(v, mb.reglas(v)["color"], 0, 10 ** 9)
            self.assertEqual(m["li"] > mb.EQUILIBRIO, alto)


if __name__ == "__main__":
    unittest.main()
