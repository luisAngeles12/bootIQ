import os
import sys
import unittest
from pathlib import Path

try:
    import numpy as np
    import pandas  # noqa: F401
    import scipy  # noqa: F401
    import sklearn  # noqa: F401
except ImportError:
    raise unittest.SkipTest("requiere numpy, pandas, scipy y scikit-learn")

os.environ.setdefault("BOOTIQ_TRABAJO", "")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "investigacion_replay_20261230"))
import medio_88


class Medio(unittest.TestCase):
    def test_precio_usa_solo_el_pasado_y_caduca(self):
        t, p = np.array([10., 20., 21.]), np.array([1., 2., 3.])
        r = medio_88.precio(t, p, np.array([9., 10., 20.5, 21., 51., 52.]))
        np.testing.assert_array_equal(r, [np.nan, 1, 2, 3, 3, np.nan])


if __name__ == "__main__":
    unittest.main()
