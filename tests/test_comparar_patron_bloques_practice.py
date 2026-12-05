"""Validación de selección exclusivamente TRAIN y bloqueo de datos falsos."""
import copy
import unittest
from datetime import datetime, timedelta, timezone

from comparar_patron_bloques_practice import comparar_bloques


def bloque(dia, etiqueta_neutra, pnl_neutro, pnl_otro):
    base = datetime(2026, 11, dia, 12, tzinfo=timezone.utc)
    ops = []
    for i in range(20):
        tipo = "CALL_ZONA_NEUTRA" if i < 4 else "RECHAZO_COMPRADOR_SOPORTE"
        pnl = pnl_neutro if i < 4 else pnl_otro
        ops.append({
            "order_id": str(dia * 100 + i),
            "fecha": (base + timedelta(minutes=i)).isoformat(),
            "estado": "CERRADA",
            "modo_cuenta_configurado": "PRACTICE",
            "estado_operacion": "OPERADA_DIRECTA",
            "activo": "USDINR-OTC",
            "accion_precio": tipo,
            "resultado": str(pnl),
        })
    return {
        "estado": "BLOQUE_20_CERRADO", "modo": "PRACTICE",
        "resultado": {"neto": round(sum(float(op["resultado"]) for op in ops), 2)},
        "operaciones": ops,
    }


class ComparadorBloquesTests(unittest.TestCase):
    def test_hipotesis_train_congelada_aunque_test_invierta_resultado(self):
        train = bloque(10, "CALL_ZONA_NEUTRA", -25, 20.75)
        test = bloque(11, "CALL_ZONA_NEUTRA", 20.75, -25)
        resultado = comparar_bloques([train, test])
        self.assertEqual(resultado["categoria_congelada"], "CALL_ZONA_NEUTRA")
        self.assertEqual(resultado["test_categoria"]["ganadas"], 4)
        self.assertEqual(resultado["test_restantes"]["ganadas"], 0)
        self.assertFalse(resultado["autoriza_operaciones"])
        self.assertFalse(resultado["cambios_en_selector"])

    def test_intervalo_wilson_y_metricas_por_dia_no_autorizan(self):
        train = bloque(10, "", -25, 20.75)
        test_a = bloque(11, "", -25, 20.75)
        test_b = bloque(12, "", 20.75, -25)
        r = comparar_bloques([train, test_a, test_b])
        self.assertEqual(r["numero_dias_test"], 2)
        self.assertEqual(len(r["test_por_dia_utc"]), 2)
        self.assertEqual(r["test_baseline"]["minutos_independientes"], 40)
        self.assertEqual(r["test_categoria"]["minutos_independientes"], 8)
        self.assertIsNotNone(r["test_baseline"]["wilson_inferior_95_pct"])
        self.assertFalse(r["demostracion_mejora_rentabilidad"])
        self.assertFalse(r["replica_direccion_del_deterioro_en_cada_bloque"])
        self.assertFalse(r["autoriza_operaciones"])

    def test_operaciones_simultaneas_no_inflan_wilson(self):
        train = bloque(10, "", -25, 20.75)
        test = bloque(11, "", -25, 20.75)
        # Dos órdenes válidas en el mismo minuto y distintos activos:
        # siguen siendo dos cierres, pero un único minuto estadístico.
        test["operaciones"][1]["fecha"] = test["operaciones"][0]["fecha"]
        test["operaciones"][1]["activo"] = "EURUSD"
        r = comparar_bloques([train, test])
        self.assertEqual(r["test_baseline"]["n"], 20)
        self.assertEqual(r["test_baseline"]["minutos_independientes"], 19)
        self.assertEqual(r["test_baseline"]["simultaneas_mismo_minuto"], 1)

    def test_acepta_informes_del_generador_oficial_sin_transformarlos(self):
        from control_bloques_20_practice import preparar_informe
        informes = []
        for dia in (10, 11):
            operaciones = bloque(dia, "", -25, 20.75)["operaciones"]
            generado = preparar_informe(
                operaciones, [op["order_id"] for op in operaciones],
                f"202611{dia:02d}T120000000000Z"
            )
            self.assertEqual(generado["estado"], "BLOQUE_20_CERRADO")
            self.assertEqual(len(generado["operaciones"]), 20)
            informes.append(generado)
        r = comparar_bloques(informes)
        self.assertEqual(r["estado"], "HIPOTESIS_CONGELADA_EVALUADA_SOLO_LECTURA")
        self.assertEqual(r["test_baseline"]["n"], 20)
        self.assertFalse(r["autoriza_operaciones"])

    def test_no_declara_perdedor_al_grupo_con_menor_ganancia(self):
        train = bloque(10, "", 20.75, 21.25)
        test = bloque(11, "", -25, -25)
        r = comparar_bloques([train, test])
        self.assertEqual(r["estado"], "SIN_CATEGORIA_PERDEDORA_EN_TRAIN")
        self.assertTrue(r["hipotesis_descartada_por_falta_de_perdida"])
        self.assertNotIn("categoria_congelada", r)
        self.assertFalse(r["autoriza_operaciones"])
        self.assertFalse(r["cambios_en_selector"])

    def test_bootstrap_no_se_presenta_como_evidencia_selector_v3(self):
        train = bloque(10, "", -25, 20.75)
        test = bloque(11, "", -25, 20.75)
        for b in (train, test):
            for op in b["operaciones"]:
                op["origen_autoridad"] = "BOOTSTRAP_PRACTICE_SIN_HISTORIAL"
        r = comparar_bloques([train, test])
        self.assertTrue(r["autoridad_comparable"])
        self.assertFalse(r["procedencia_aporta_evidencia_del_cerebro_v3"])
        self.assertEqual(r["origenes_test"]["BOOTSTRAP_PRACTICE_SIN_HISTORIAL"], 20)
        self.assertFalse(r["demostracion_mejora_rentabilidad"])

    def test_no_compara_cohortes_de_bootstrap_con_cerebro(self):
        train = bloque(10, "", -25, 20.75)
        test = bloque(11, "", -25, 20.75)
        for op in train["operaciones"]:
            op["origen_autoridad"] = "BOOTSTRAP_PRACTICE_SIN_HISTORIAL"
        for op in test["operaciones"]:
            op["origen_autoridad"] = "CEREBRO_UNICO"
        r = comparar_bloques([train, test])
        self.assertEqual(r["estado"], "AUTORIDADES_NO_COMPARABLES")
        self.assertNotIn("categoria_congelada", r)
        self.assertFalse(r["autoriza_operaciones"])

    def test_no_confunde_reporte_resumido_con_cierres(self):
        train = bloque(10, "", -25, 20.75)
        test = bloque(11, "", -25, 20.75)
        test["operaciones"] = []
        with self.assertRaisesRegex(ValueError, "20_CIERRES"):
            comparar_bloques([train, test])

    def test_no_suma_order_id_repetidos(self):
        train = bloque(10, "", -25, 20.75)
        test = bloque(11, "", -25, 20.75)
        test["operaciones"][0]["order_id"] = train["operaciones"][0]["order_id"]
        with self.assertRaisesRegex(ValueError, "ORDER_ID_REPETIDO"):
            comparar_bloques([train, test])

    def test_no_acepta_pnl_incongruente(self):
        train = bloque(10, "", -25, 20.75)
        test = bloque(11, "", -25, 20.75)
        test["resultado"]["neto"] += 100
        with self.assertRaisesRegex(ValueError, "PNL_NO_COINCIDE"):
            comparar_bloques([train, test])

    def test_solo_un_bloque_no_es_prueba_oos(self):
        resultado = comparar_bloques([bloque(10, "", -25, 20.75)])
        self.assertEqual(resultado["estado"], "FALTA_TEST_INDEPENDIENTE")
        self.assertFalse(resultado["autoriza_operaciones"])

    def test_bloques_desordenados_se_rechazan(self):
        with self.assertRaisesRegex(ValueError, "DESORDENADOS"):
            comparar_bloques([bloque(11, "", -25, 20.75), bloque(10, "", -25, 20.75)])

    def test_el_segundo_bloque_no_cambia_la_hipotesis_elegida(self):
        train = bloque(10, "", -25, 20.75)
        test = bloque(11, "", -25, 20.75)
        a = comparar_bloques([train, test])
        otro = copy.deepcopy(test)
        for op in otro["operaciones"]:
            op["resultado"] = "20.75" if float(op["resultado"]) < 0 else "-25"
        otro["resultado"]["neto"] = sum(float(op["resultado"]) for op in otro["operaciones"])
        b = comparar_bloques([train, otro])
        self.assertEqual(a["categoria_congelada"], b["categoria_congelada"])
        self.assertNotEqual(a["test_categoria"], b["test_categoria"])


if __name__ == "__main__":
    unittest.main()
