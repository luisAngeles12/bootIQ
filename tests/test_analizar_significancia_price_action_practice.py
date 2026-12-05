"""Regresiones exactas del análisis exploratorio de patrones."""
import unittest

from analizar_significancia_price_action_practice import (
    _cola_hipergeometrica, analizar_informe,
)
from test_comparar_patron_bloques_practice import bloque


class ContrastesPriceActionTests(unittest.TestCase):
    def test_fisher_cuatro_derrotas_de_veinte(self):
        self.assertAlmostEqual(
            _cola_hipergeometrica(0, 4, 12, 20),
            0.014447884416924664, places=10
        )

    def test_ajuste_holm_no_declara_filtro_con_falsa_certidumbre(self):
        b = bloque(10, "", -25, 20.75)
        # 4 derrotas en neutra; 16 victorias en otra categoria.
        r = analizar_informe(b)
        self.assertEqual(r["numero_hipotesis_contrastadas"], 2)
        neutral = next(x for x in r["categorias"]
                       if x["categoria"] == "CALL_ZONA_NEUTRA")
        self.assertAlmostEqual(neutral["p_fisher_unilateral_menos_aciertos"],
                               0.0002064, places=5)
        self.assertTrue(neutral["destaca_tras_holm_005"])
        self.assertFalse(r["autoriza_operaciones"])
        self.assertTrue(r["resultado_exploratorio_no_confirma_ventaja"])

    def test_con_cinco_categorias_el_ajuste_holm_incluye_todas(self):
        b = bloque(10, "", -25, 20.75)
        # 4 pérdidas concentradas y 4 grupos ganadores de 4.
        for j in range(4, 20):
            b["operaciones"][j]["accion_precio"] = f"GRUPO_{(j-4)//4}"
        r = analizar_informe(b)
        self.assertEqual(r["numero_hipotesis_contrastadas"], 5)
        neutral = next(x for x in r["categorias"]
                       if x["categoria"] == "CALL_ZONA_NEUTRA")
        self.assertTrue(neutral["destaca_tras_holm_005"])
        self.assertFalse(r["autoriza_operaciones"])

    def test_no_admite_informe_que_cambie_resultado(self):
        b = bloque(10, "", -25, 20.75)
        b["resultado"]["neto"] = -999
        with self.assertRaisesRegex(ValueError, "PNL_NO_COINCIDE"):
            analizar_informe(b)


if __name__ == "__main__":
    unittest.main()
