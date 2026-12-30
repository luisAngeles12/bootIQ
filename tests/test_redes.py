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
import redes


def velas(colores=None, n=1500):
    r = np.random.default_rng(0).normal(0, 1e-3, n) if colores is None else np.array(colores) * 1e-3
    c = 100 * np.exp(r.cumsum())
    o = np.r_[100, c[:-1]]
    return pd.DataFrame({"activo": "A", "from": np.arange(len(c)) * 60, "open": o, "close": c, "max": np.maximum(o, c) * 1.0002,
                         "min": np.minimum(o, c) * .9998, "volume": 1.0})


class Redes(unittest.TestCase):
    def test_cuadrantes(self):
        e = redes.estrategias(velas([1, 1, -1, 1, 1] + [1] * 5), 1)
        self.assertEqual(e["mhi_1"][4], -1)  # ultimas tres: -,+,+ ; minoria roja, entra en la vela 5
        self.assertEqual(e["mhi_2"][5], -1)
        self.assertEqual(e["mhi_3"][6], -1)
        self.assertEqual(e["milhao"][4], 1)
        self.assertEqual(e["tres_vecinos"][2], -1)
        self.assertEqual(e["torres_gemelas"][3], 1)
        self.assertEqual(e["padron_23"][0], 1)
        self.assertTrue(np.isnan(e["mhi_1"][3]))

    def test_no_mira_el_futuro(self):
        v = velas()
        a, b = redes.estrategias(v, 1), redes.estrategias(v[:1000], 1)
        self.assertEqual(len(a), 16)
        for k in a:
            np.testing.assert_array_equal(np.asarray(a[k][:1000], float), np.asarray(b[k], float), err_msg=k)
            self.assertTrue((pd.Series(a[k]).fillna(0) != 0).any(), k)

    def test_martingala_al_azar_pierde(self):
        v = redes.mb.preparar(velas(n=60000))
        t = redes.martingala(v, redes.estrategias(v, 1)["mhi_1"], .85)
        self.assertIn("resultado por ciclo -", t)


if __name__ == "__main__":
    unittest.main()
