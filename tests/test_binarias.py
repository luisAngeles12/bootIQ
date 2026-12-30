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
import binarias as bi


def m1(n, semilla=0):
    r = np.random.default_rng(semilla).normal(0, 1e-3, n)
    c = 100 * np.exp(r.cumsum())
    o = np.r_[100, c[:-1]]
    return pd.DataFrame({"activo": "A", "from": np.arange(n) * 60, "open": o, "close": c, "max": np.maximum(o, c),
                         "min": np.minimum(o, c), "volume": 1.0})


class Binarias(unittest.TestCase):
    def test_etiqueta_vela_siguiente_y_entrada_tarde(self):
        v = m1(60)
        w = bi.agrupar(v.copy(), 15)
        self.assertEqual(w.loc[0, "y"], np.sign(v["close"][29] - v["open"][15]))
        self.assertEqual(w.loc[0, "y2"], np.sign(v["close"][29] - v["close"][15]))
        self.assertTrue(np.isnan(w["y"].iloc[-1]))

    def test_hueco_no_se_opera(self):
        v = m1(60)
        self.assertTrue(np.isnan(bi.agrupar(v.drop(index=range(16, 24)), 15).loc[0, "y"]))

    def test_no_mira_el_futuro(self):
        v = m1(15 * 200)
        a, b = bi.agrupar(v.copy(), 15), bi.agrupar(v[:15 * 150].copy(), 15)
        for k, x in bi.mb.reglas(a).items():
            np.testing.assert_array_equal(x[:150].values, bi.mb.reglas(b)[k].values, err_msg=k)


if __name__ == "__main__":
    unittest.main()
