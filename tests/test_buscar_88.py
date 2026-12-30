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
import buscar_88 as b


class Buscar(unittest.TestCase):
    def setUp(self):
        n = 4000
        r = np.random.default_rng(1).normal(0, 1e-4, (n, 3)).cumsum(axis=0)
        self.t = b.INICIO + 60 * np.arange(n) + 8 * 3600
        self.c = pd.DataFrame(r, index=self.t, columns=["EURGBP", "EURUSD", "GBPUSD"])
        self.o = self.c["EURGBP"].shift(1)

    def test_resultado_es_la_vela_siguiente(self):
        y = b.resultados(self.t, self.c["EURGBP"], self.o, 1)
        x = self.c["EURGBP"].values
        self.assertEqual(y[100], np.sign(x[101] - x[100]))
        y5 = b.resultados(self.t, self.c["EURGBP"], self.o, 5)
        self.assertEqual(y5[100], np.sign(x[105] - x[100]))
        self.assertEqual(b.resultados(self.t, self.c["EURGBP"], self.o, 1, 1)[100], np.sign(x[102] - x[101]))

    def test_no_mira_el_futuro(self):
        a, z = b.movimientos(self.c, "EURGBP"), b.movimientos(self.c[:3000], "EURGBP")
        for k in a:
            np.testing.assert_allclose(a[k][:3000], z[k], atol=1e-6, err_msg=k)
        f, g = b.filtros(self.t, self.c["EURGBP"]), b.filtros(self.t[:3000], self.c["EURGBP"][:3000])
        for k in f:
            np.testing.assert_array_equal(f[k][:3000], g[k])

    def test_medir(self):
        y = np.r_[np.ones(60), -np.ones(40), 0, np.nan]
        t = b.INICIO + 3600 * np.arange(102)
        n, wr, li = b.medir(t, y, np.arange(102), np.ones(102), 0, b.VALIDA)
        self.assertEqual((n, round(wr)), (100, 60))
        self.assertLess(li, 60)


if __name__ == "__main__":
    unittest.main()
