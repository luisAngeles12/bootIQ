"""Análisis de similitudes TRAIN/TEST: solo evidencia, sin autoridad de trading."""
import unittest
from datetime import datetime, timezone

from auditar_calidad_setup_practice import _analizar_combinaciones


def cierre(oid, dia, pnl, pa, calidad="BUENA"):
    fecha = datetime(2026, 11, dia, 12, 0, tzinfo=timezone.utc)
    return (fecha, str(oid), float(pnl), {
        "calidad_setup": calidad, "pa_tipo": pa,
        "patron": "CHOCH" if calidad == "PREMIUM" else "PULLBACK",
        "tipo_setup": "RECHAZO_ALCISTA" if calidad == "PREMIUM" else "CONTINUACION",
        "direccion": "call",
    })


class SimilitudesSetupTests(unittest.TestCase):
    def test_replicacion_de_signo_no_confunde_mejora_productiva(self):
        filas = [
            cierre(i, 10 + i % 3, 20.75, "RECHAZO", "PREMIUM")
            for i in range(10)
        ] + [
            cierre(100+i, 10+i % 3, -25, "NEUTRO", "BUENA")
            for i in range(10)
        ] + [
            cierre(200+i, 20+i%3, 20.75, "RECHAZO", "PREMIUM")
            for i in range(10)
        ] + [
            cierre(300+i, 20+i%3, -25, "NEUTRO", "BUENA")
            for i in range(10)
        ]
        resultado = _analizar_combinaciones(filas, "2026-11-15", 8)
        x = next(x for x in resultado["combinaciones"]
                 if x["campos"] == ["calidad_setup", "pa_tipo"]
                 and x["valores"] == ["PREMIUM", "RECHAZO"])
        self.assertEqual(x["train"]["n"], 10)
        self.assertEqual(x["train_complemento"]["n"], 10)
        self.assertEqual(x["test"]["n"], 10)
        self.assertEqual(x["test_complemento"]["n"], 10)
        self.assertEqual(x["diferencia_wr_train_vs_complemento_pp"], 100.0)
        self.assertEqual(x["diferencia_wr_test_vs_complemento_pp"], 100.0)
        self.assertTrue(x["replica_signo_en_test"])
        self.assertFalse(x["permite_cambio_selector"])
        self.assertFalse(resultado["autoriza_operaciones"])

    def test_patron_train_favorable_pero_test_perdedor_no_replica(self):
        filas = [
            cierre(i, 10, 20.75, "RECHAZO", "PREMIUM") for i in range(8)
        ] + [
            cierre(i+30, 11, -25, "NEUTRO", "BUENA") for i in range(8)
        ] + [
            cierre(i+60, 20, -25, "RECHAZO", "PREMIUM") for i in range(8)
        ] + [
            cierre(i+90, 21, 20.75, "NEUTRO", "BUENA") for i in range(8)
        ]
        r = _analizar_combinaciones(filas, "2026-11-15", 8)
        x = next(x for x in r["combinaciones"]
                 if x["campos"] == ["calidad_setup", "pa_tipo"]
                 and x["valores"] == ["PREMIUM", "RECHAZO"])
        self.assertEqual(x["diferencia_wr_test_vs_complemento_pp"], -100.0)
        self.assertFalse(x["replica_signo_en_test"])
        self.assertFalse(x["permite_cambio_selector"])

    def test_no_construye_hipotesis_de_marcadores_sin_datos(self):
        rows = [cierre(i, 10, -25, "SIN_DATOS") for i in range(9)]
        r = _analizar_combinaciones(rows, "2026-11-15", 8)
        self.assertFalse(any(
            "SIN_DATOS" in x["valores"]
            for x in r["combinaciones"]
        ))


if __name__ == "__main__":
    unittest.main()
