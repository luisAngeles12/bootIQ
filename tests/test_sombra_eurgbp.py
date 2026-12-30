import ast
import json
import sys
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
import sombra_eurgbp_5min as s


class Sombra(unittest.TestCase):
    def test_en_vivo_da_las_mismas_senales_que_la_prueba(self):
        n = 5000
        t = p.T("2026-11-16") + 60 * np.arange(n)
        c = pd.DataFrame(np.random.default_rng(3).standard_t(3, (n, 3)).cumsum(axis=0) * 5e-5, index=t, columns=p.SERIES)
        c.iloc[3000:3100] = np.nan
        modelo = json.loads((RAIZ / "modelos_experimentales" / "eurgbp_5min_v1.json").read_text(encoding="utf8"))
        todas = p.senales(t, c, modelo)
        velas = {k: {int(a): (1.0, float(np.exp(b))) for a, b in c[k].dropna().items()} for k in p.SERIES}
        ny = pd.to_datetime(t, unit="s", utc=True).tz_convert("America/New_York").hour
        libres = np.flatnonzero((np.arange(n) > 2500) & (np.arange(n) < n - 10) & ((ny < 15) | (ny > 20)) & c.notna().all(axis=1).values)
        con = [i for i in libres if any(x[i] for x in todas.values())]
        self.assertGreater(len(con), 20)
        for i in con[:60] + list(libres[::60]):
            esperado = {k: int(x[i]) for k, x in todas.items() if x[i]}
            self.assertEqual(s.senales_de(velas, int(t[i]), modelo), esperado)

    def test_cierre_usa_el_precio_de_entrada(self):
        eg = {60 * k: (1.0, 1.0 + k * 1e-5) for k in range(1, 8)}
        fila = lambda precio, lado: dict(zip(s.COLUMNAS, (60, "x", lado, 2, precio, True, 89, "", "")))
        filas = [fila(1.0, 1), fila(1.0, -1), fila(eg[360][1], 1)]
        self.assertEqual(s.cerrar(filas, {p.SERIES[0]: eg}), 3)  # vence al cierre de la vela 360
        self.assertEqual([f["gana"] for f in filas], [1, -1, 0])
        pendiente = [fila(1.0, 1)]
        self.assertEqual(s.cerrar(pendiente, {p.SERIES[0]: {k: v for k, v in eg.items() if k <= 360}}), 0)

    def test_guardar_leer_y_resumen(self):
        original, s.CSV = s.CSV, RAIZ / "tests" / "_sombra_prueba.csv"
        try:
            base = dict(zip(s.COLUMNAS, (60, "x", 1, 2.0, 1.0, True, 89, 1.1, 1)))
            s.guardar([base, base | {"abierto": False, "gana": -1}, base | {"cierre": "", "gana": ""}])
            filas = s.leer()
        finally:
            s.CSV.unlink(missing_ok=True)
            s.CSV = original
        self.assertEqual([f["gana"] for f in filas], [1, -1, ""])
        r = s.resumen(filas)
        self.assertIn("todas: 2, acierto 50.0%", r)
        self.assertIn("comprables: 1 de 430, acierto 100.0% | pago medio 89% | minimo 52.9%", r)

    def test_turbo(self):
        x = {"turbo": {"actives": {"1": {"name": "front.EURGBP-op", "enabled": True, "option": {"profit": {"commission": 11}}}}}}
        self.assertEqual(s.turbo(types.SimpleNamespace(get_all_init_v2=lambda timeout: x))[:2], (True, 89))
        self.assertEqual(s.turbo(types.SimpleNamespace(get_all_init_v2=lambda timeout: None))[:2], (False, None))

    def test_no_hay_ordenes(self):
        arbol = ast.parse((RAIZ / "sombra_eurgbp_5min.py").read_text(encoding="utf8"))
        usados = {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
        self.assertFalse({x for x in usados if x.startswith(("buy", "place", "sell", "change_balance"))})


if __name__ == "__main__":
    unittest.main()
