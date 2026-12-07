"""Equivalencia del calculo optimizado de rachas; sin broker."""
import unittest
from unittest.mock import patch
import pandas as pd
import sys
import types

# Configuracion sintetica exclusiva de esta importacion: no requiere config local.
from unittest.mock import patch as _patch
with _patch.dict(sys.modules, {"config": types.SimpleNamespace(HISTORIAL_CSV="historial_no_usado.csv")}):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("estadisticas_regresion_aislada", Path(__file__).resolve().parents[1] / "estadisticas.py")
    e = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e)


class RachaRegresion(unittest.TestCase):
    def test_equivalencia_con_algoritmo_anterior(self):
        for resultados in ([], [1], [-1], [-1,0,-2], [1,-2,0,-3],
                           [-1,-2,1,0,-3], [-1,0,1], [0,0]):
            df = pd.DataFrame({"activo":["A"]*len(resultados),
                "resultado":resultados,
                "fecha":pd.date_range("2026-01-01",periods=len(resultados),freq="min")})
            esperado = (0,None)
            n, fecha = 0,None
            for _, fila in df.sort_values("fecha").iloc[::-1].iterrows():
                if fila["resultado"] < 0:
                    n += 1
                    fecha = fila["fecha"]
                elif fila["resultado"] > 0:
                    break
            esperado = (n,fecha)
            with self.subTest(resultados=resultados):
                self.assertEqual(e.perdidas_consecutivas_activo("A",df=df),esperado)

    def test_filtra_activo_y_ordena(self):
        df = pd.DataFrame({"activo":["A","B","A","A"],"resultado":[-1,-9,1,-2],
            "fecha":pd.to_datetime(["2026-01-03","2026-01-04","2026-01-01","2026-01-02"])})
        with patch.object(e,"cargar_historial_cerrado",side_effect=AssertionError("lectura no permitida")):
            self.assertEqual(e.perdidas_consecutivas_activo("A",df=df),(2,pd.Timestamp("2026-01-02")))
            self.assertEqual(e.perdidas_consecutivas_activo("C",df=df),(0,None))
