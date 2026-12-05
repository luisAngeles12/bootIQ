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
