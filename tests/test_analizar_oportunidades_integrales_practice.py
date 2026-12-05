import unittest
from datetime import datetime, timedelta, timezone

from analizar_oportunidades_integrales_practice import analizar, _features


def fila(i, day, pnl, patron="CHOCH bajista", modo="PRACTICE", estado="CERRADA", minuto=0):
    return {
        "order_id": str(i),
        "fecha": f"2026-11-{day:02d} 12:{minuto:02d}:00+00:00",
        "estado": estado,
        "estado_operacion": "OPERADA_DIRECTA",
        "modo_cuenta_configurado": modo,
        "resultado": str(pnl),
        "patron": patron,
        "direccion": "put",
        "direccion_tendencia": "BAJISTA",
        "rsi": "45", "ema9": "1", "ema21": "2",
        "bb_inferior": "1", "bb_media": "2", "bb_superior": "3",
        "precio_cierre_indicadores": "2.5",
        "precio_senal_open": "2", "precio_senal_close": "1.8",
        "precio_senal_high": "2.1", "precio_senal_low": "1.7",
    }


class OportunidadesIntegralesTest(unittest.TestCase):
    def test_no_confunde_abiertas_ni_real(self):
        rows = [fila(1, 12, 20), fila(2, 12, -25, modo="REAL"),
                fila(3, 12, 20, estado="ABIERTA")]
        r = analizar(rows, 2, 2)
        self.assertEqual(r["operaciones_validas"], 1)
        self.assertEqual(r["descartes"]["NO_PRACTICE"], 1)
        self.assertEqual(r["descartes"]["NO_CERRADA"], 1)

    def test_no_valida_si_no_hay_dias_separados(self):
        r = analizar([fila(i, 12, 20) for i in range(5)], 2, 2)
        self.assertEqual(r["estado"], "SIN_DIAS_INDEPENDIENTES")
        self.assertIsNone(r["candidato"])

    def test_excluye_fechas_sin_zona_y_analiza_fechas_utc(self):
        rows = [
            fila(1, 10, 20),
            fila(2, 11, -25),
            fila(3, 12, 20),
        ]
        rows[0]["fecha"] = datetime(
            2026, 11, 10, 12, tzinfo=timezone.utc
        ).isoformat()
        rows[1]["fecha"] = datetime(
            2026, 11, 11, 12, tzinfo=timezone.utc
        ).isoformat()
        rows[2]["fecha"] = "2026-11-12T12:00:00"
        result = analizar(rows, 2, 2)
        self.assertEqual(result["estado"], "ANALISIS_NO_OPERABLE")
        self.assertEqual(result["operaciones_validas"], 2)
        self.assertEqual(result["descartes"]["FECHA_SIN_ZONA_HORARIA"], 1)
        self.assertIsNone(result["candidato"])

    def test_grupos_locales_separados_de_utc_solo_en_modo_explicito(self):
        rows = [
            fila(1, 10, 20),
            fila(2, 11, -25),
            fila(3, 20, 20),
            fila(4, 21, -25),
            fila(5, 22, 20, modo="REAL"),
        ]
        rows[0]["fecha"] = "2026-11-10 12:00:00"
        rows[1]["fecha"] = "2026-11-11 12:00:00"

        estricto = analizar(rows, 2, 2)
        self.assertEqual(estricto["operaciones_validas"], 2)
        self.assertEqual(
            estricto["descartes"]["FECHA_SIN_ZONA_HORARIA"], 2
        )

        ampliado = analizar(
            rows,
            2,
            2,
            permitir_grupos_sin_zona_separados=True,
            solo_modo_practice=True,
        )
        self.assertEqual(ampliado["operaciones_validas"], 4)
        self.assertEqual(ampliado["procedencia"], {"CSV_MODO_PRACTICE": 4})
        self.assertEqual(
            ampliado["marcas_sin_zona_horaria"],
            {"total": 2, "train": 2, "test_oos": 0},
        )
        self.assertEqual(ampliado["train"]["minutos_distintos"], 2)
        self.assertEqual(ampliado["test_oos"]["minutos_distintos"], 2)
        self.assertTrue(ampliado["solo_modo_practice"])
        self.assertTrue(ampliado["grupos_sin_zona_separados_permitidos"])
        self.assertFalse(ampliado["candidato"])

    def test_grupos_locales_y_utc_que_se_solapan_siguen_fallando(self):
        rows = [fila(1, 10, 20), fila(2, 11, -25)]
        rows[0]["fecha"] = "2026-11-10 12:00:00"
        rows[1]["fecha"] = "2026-11-11 12:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "ZONAS_HORARIAS_NO_ORDENABLES"):
            analizar(
                rows,
                2,
                2,
                permitir_grupos_sin_zona_separados=True,
            )

    def test_metricas_separan_procedencia_legacy_y_practice(self):
        legacy = [fila(1, 10, 20, modo=""), fila(2, 11, -25, modo="")]
        for index, row in enumerate(legacy, start=1):
            row["order_id"] = f"1445000000{index}"
            row["fecha"] = f"2026-11-{9 + index:02d} 12:00:00"
            row["origen_autoridad"] = "BOOTSTRAP_PRACTICE_SIN_HISTORIAL"

        practice = [fila(3, 20, 20), fila(4, 21, -25)]
        result = analizar(
            legacy + practice,
            2,
            2,
            permitir_grupos_sin_zona_separados=True,
        )

        self.assertEqual(
            result["procedencia"],
            {
                "USUARIO_DECLARADO_LEGADO_SIN_MODO": 2,
                "CSV_MODO_PRACTICE": 2,
            },
        )
        self.assertEqual(
            result["train"]["procedencia"],
            {"USUARIO_DECLARADO_LEGADO_SIN_MODO": 2},
        )
        self.assertEqual(
            result["test_oos"]["procedencia"],
            {"CSV_MODO_PRACTICE": 2},
        )

    def test_features_mercado_indicadores_vela(self):
        f = _features(fila(1, 12, 20))
        self.assertEqual(f["rsi_zona"], "30_A_70")
        self.assertEqual(f["ema_direccion"], "BAJISTA")
        self.assertEqual(f["bb_ubicacion"], "MITAD_SUPERIOR")
        self.assertEqual(f["direccion_contra_tendencia"], "A_FAVOR")
        self.assertEqual(f["vela_senal_cuerpo"], "CUERPO_MEDIO")

    def test_senal_simultanea_no_crea_muestra_independiente_falsa(self):
        rows = []
        i = 0
        for day in range(10, 20):
            for k in range(10):
                i += 1
                a = k < 5
                train = day <= 15
                pnl = 20 if (a == train) else -25
                # Se conservaron fechas idénticas como en el fixture
                # antiguo: 100 operaciones, solo 10 minutos únicos.
                rows.append(fila(i, day, pnl, "A" if a else "B"))
        r = analizar(rows, 15, 10)
        self.assertEqual(r["estado"], "ANALISIS_NO_OPERABLE")
        self.assertIsNone(r["candidato"])
        self.assertLess(r["train"]["minutos_distintos"], 15)
        self.assertFalse(r.get("operativa_autorizada", False))

    def test_holdout_no_se_utiliza_para_escoger_candidato(self):
        rows = []
        i = 0
        for day in range(10, 20):
            for k in range(10):
                i += 1
                # En TRAIN el patron A domina; en TEST se deteriora.
                a = k < 5
                train = day <= 15
                pnl = (20 if (a == train) else -25)
                rows.append(fila(i, day, pnl, "A" if a else "B", minuto=k))
        r = analizar(rows, 15, 10)
        self.assertEqual(r["estado"], "ANALISIS_NO_OPERABLE")
        # Cada trade representa un minuto distinto; la prueba anterior
        # concentraba 10 trades en 12:00 y no cumplia el minimo OOS.
        self.assertGreaterEqual(r["train"]["minutos_distintos"], 15)
        self.assertEqual(r["candidato"]["variable"], "patron")
        self.assertEqual(r["candidato"]["valor"], "A")
        self.assertLess(r["candidato"]["test_oos"]["neto"], 0)
        self.assertFalse(r["candidato"]["supera_objetivo_oos"])
        self.assertFalse(r["candidato"]["autoriza_operaciones"])


if __name__ == "__main__":
    unittest.main()
