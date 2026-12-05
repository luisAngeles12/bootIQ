"""Captura por lote: pruebas sin red."""
import unittest
from pathlib import Path
from capturar_lote_otcharts_exploratorio import capturar, ACTIVOS


class LoteTest(unittest.TestCase):
    def test_captura_completa(self):
        def descargar(a, n, k):
            return [{"from": 1760000040+i*60} for i in range(200)]
        r = capturar("dummy", ".", descargar_fn=descargar,
                     guardar_fn=lambda f, c: Path("prueba.csv"))
        self.assertTrue(r["lote_completo"])
        self.assertEqual(r["solicitudes_intentadas"], 5)
        self.assertTrue(all(x["cumple_minimos_estructurales"] for x in r["resultados"]))
        self.assertFalse(r["autoriza_memoria_productiva"])

    def test_limite_api_detiene_lote(self):
        llamadas = []
        def descargar(a, n, k):
            llamadas.append(a)
            raise RuntimeError("OTCHARTS_HTTP_429")
        r = capturar("dummy", ".", descargar_fn=descargar)
        self.assertEqual(llamadas, [ACTIVOS[0]])
        self.assertFalse(r["lote_completo"])
        self.assertEqual(r["solicitudes_intentadas"], 1)
        self.assertEqual(r["resultados"][1]["estado"], "NO_CONSULTADO")

    def test_duplicados_y_clave_ausente(self):
        with self.assertRaises(ValueError):
            capturar("dummy", ".", activos=[ACTIVOS[0]]*2)
        with self.assertRaises(ValueError):
            capturar(None, ".")

    def test_muestra_corta_no_equivale_a_backtest(self):
        r = capturar("dummy", ".", activos=ACTIVOS[:1],
                     descargar_fn=lambda *a: [{"from": 1760000040}],
                     guardar_fn=lambda *a: Path("prueba.csv"))
        self.assertTrue(r["lote_completo"])
        self.assertFalse(r["resultados"][0]["cumple_minimos_estructurales"])
