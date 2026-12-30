import os
import sys
import unittest
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
except ImportError:
    raise unittest.SkipTest("requiere numpy y pandas")

RAIZ = Path(__file__).resolve().parents[1]
os.environ.setdefault("BOOTIQ_TRABAJO", str(RAIZ.parent))
sys.path[:0] = [str(RAIZ), str(RAIZ / "investigacion_replay_20261230")]

import evaluar_binance as ev


def barras(precios, activo="X", inicio=0):
    return pd.DataFrame({"activo": activo, "from": [inicio + 60 * i for i in range(len(precios))],
                         "real": 0, "open": precios})


class Salidas(unittest.TestCase):
    def test_entra_en_la_apertura_siguiente(self):
        b = ev.salidas(barras([100, 200, 202, 210]), (1, 2))
        self.assertAlmostEqual(b["r1"][0], 100.0)  # 200 -> 202, no usa el 100 de la senal
        self.assertAlmostEqual(b["r2"][0], 500.0)
        self.assertTrue(np.isnan(b["r1"][2]))

    def test_hueco_y_cambio_de_activo_no_dan_retorno(self):
        b = barras([100, 101, 102, 103])
        b.loc[2:, "from"] += 60
        self.assertTrue(np.isnan(ev.salidas(b, (1,))["r1"][0]))
        dos = pd.concat([barras([1, 2]), barras([3, 4], "Y", 120)])
        self.assertTrue(ev.salidas(dos, (1,))["r1"].isna().all())


class Resumen(unittest.TestCase):
    def test_resta_el_coste(self):
        media, _, gana = ev.resumen(np.array([20.0, 0.0]), [1, 2], 10)
        self.assertAlmostEqual(media, 0.0)
        self.assertAlmostEqual(gana, 50.0)

    def test_agrupar_por_dia_no_infla_la_evidencia(self):
        r = np.random.default_rng(0).normal(5, 50, 200)
        _, suelto, _ = ev.resumen(r, np.arange(200), 0)
        _, repetido, _ = ev.resumen(np.repeat(r, 20), np.repeat(np.arange(200), 20), 0)
        self.assertAlmostEqual(suelto, repetido, places=6)

    def test_control_positivo(self):
        r = np.random.default_rng(1).normal(25, 80, 2000)
        media, t, _ = ev.resumen(r, np.arange(2000) // 10, 10)
        self.assertGreater(media, 0)
        self.assertGreater(t, 2)


if __name__ == "__main__":
    unittest.main()
