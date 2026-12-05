"""Regresiones del analizador de resultados hipoteticos en sombra."""
import json
import tempfile
import unittest
from pathlib import Path
from evaluar_sombra_prospectiva_practice import evaluar, evaluar_sesion


def fila(i, resultado="WIN", calidad="HIPOTETICO_VELA_COMPLETA_SIN_FILL"):
    return {"id": str(i), "decision": "NO_OPERAR",
            "resultado_hipotetico": resultado, "calidad_tiempo": calidad,
            "vela_entrada_from": str(1700000000 + 60 * i),
            "direccion": "call" if i % 2 else "put"}


class EvaluacionSombraTests(unittest.TestCase):
    def test_sesion_aisla_run_y_excluye_intentos_no_validados(self):
        with tempfile.TemporaryDirectory() as directorio:
            ledger = Path(directorio) / "ledger.jsonl"
            eventos = [
                {"evento": "INICIO", "run_id": "anterior",
                 "intento": 1, "vela_ronda": 1, "candidato_id": ""},
                {"evento": "CANDIDATA", "run_id": "anterior",
                 "intento": 1, "vela_ronda": 1, "candidato_id": "vieja"},
                {"evento": "ANALISIS_VALIDADO", "run_id": "anterior",
                 "intento": 1, "vela_ronda": 1, "candidato_id": ""},
                {"evento": "INICIO", "run_id": "nuevo",
                 "intento": 1, "vela_ronda": 2, "candidato_id": ""},
                {"evento": "CANDIDATA", "run_id": "nuevo",
                 "intento": 1, "vela_ronda": 2, "candidato_id": "valida"},
                {"evento": "ANALISIS_VALIDADO", "run_id": "nuevo",
                 "intento": 1, "vela_ronda": 2, "candidato_id": ""},
                {"evento": "INICIO", "run_id": "nuevo",
                 "intento": 2, "vela_ronda": 3, "candidato_id": ""},
                {"evento": "CANDIDATA", "run_id": "nuevo",
                 "intento": 2, "vela_ronda": 3, "candidato_id": "incompleta"},
                {"evento": "DESCARTADA", "run_id": "nuevo",
                 "intento": 2, "vela_ronda": 3, "candidato_id": ""},
            ]
            ledger.write_text(
                "".join(json.dumps(evento) + "\n" for evento in eventos),
                encoding="utf-8",
            )
            filas = [
                {**fila(1), "id": "vieja"},
                {**fila(2), "id": "valida"},
                {**fila(3), "id": "incompleta"},
            ]

            reporte = evaluar_sesion(filas, "nuevo", ledger)

        self.assertEqual(reporte["candidatas_en_sesion"], 2)
        self.assertEqual(reporte["candidatas_con_trazabilidad_unica_validada"], 1)
        self.assertEqual(reporte["filas_seleccionadas"], 1)
        self.assertEqual(reporte["filas_excluidas"], 2)
        self.assertEqual(reporte["evaluacion"]["global"]["wins"], 1)
        self.assertFalse(reporte["autoriza_operaciones"])

    def test_sesion_inexistente_da_error_explicito(self):
        with tempfile.TemporaryDirectory() as directorio:
            ledger = Path(directorio) / "ledger.jsonl"
            ledger.write_text("", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "RUN_ID_SOMBRA_NO_ENCONTRADO"):
                evaluar_sesion([], "desconocido", ledger)

    def test_12_de_20_es_60_pero_no_autoriza(self):
        r = evaluar([fila(i, "WIN" if i < 12 else "LOSS") for i in range(20)])
        self.assertEqual(r["global"]["winrate_pct"], 60.0)
        self.assertTrue(r["global"]["cumple_60_pct"])
        self.assertEqual(r["bloques_20_cumplen_60"], 1)
        self.assertTrue(r["todos_bloques_20_cumplen_60"])
        self.assertFalse(r["constancia_sombra_60_observada"])
        self.assertFalse(r["evidencia_minima_constancia"])
        self.assertLess(r["global"]["wilson_inferior_95_pct"], 60)
        self.assertFalse(r["autoriza_operaciones"])
        self.assertFalse(r["rentabilidad_demostrada"])
        self.assertIsNone(r["pnl_broker"])

    def test_13_de_20_tambien_cumple_60_sin_probar_constancia(self):
        r = evaluar([fila(i, "WIN" if i < 13 else "LOSS") for i in range(20)])
        self.assertEqual(r["global"]["winrate_pct"], 65.0)
        self.assertTrue(r["global"]["cumple_60_pct"])
        self.assertEqual(r["bloques_20_cumplen_60"], 1)
        self.assertFalse(r["constancia_sombra_60_observada"])
        self.assertFalse(r["autoriza_operaciones"])

    def test_bloques_no_son_una_promesa_de_constancia(self):
        r = evaluar([fila(i, "WIN" if i % 20 < (12 if i < 20 else 11) else "LOSS")
                     for i in range(40)])
        self.assertEqual(r["bloques_20_cumplen_60"], 1)
        self.assertFalse(r["todos_bloques_20_cumplen_60"])

    def test_rechaza_fill_desconocido_pendientes_y_duplicados(self):
        r = evaluar([fila(1), fila(1), fila(2, ""),
                     fila(3, "WIN", "SIN_VELA_POSTERIOR_EN_BUFFER"),
                     fila(4, "EMPATE"), {**fila(5), "decision": "OPERAR"}, fila(6)])
        self.assertEqual(r["resueltas_validas"], 1)
        self.assertEqual(r["pendientes_sin_resultado"], 1)
        self.assertEqual(r["descartes"]["ID_DUPLICADO_O_VACIO"], 2)
        self.assertEqual(r["descartes"]["NO_RECHAZADA"], 1)
        self.assertEqual(r["descartes"]["CALIDAD_O_RESULTADO_INVALIDO"], 1)
        self.assertEqual(r["descartes"]["EMPATE"], 1)

    def test_duplicados_se_excluyen_en_ambos_sentidos(self):
        r = evaluar([fila(1, "WIN"), fila(1, "LOSS"), fila(2, "LOSS")])
        self.assertEqual(r["resueltas_validas"], 1)
        self.assertEqual(r["global"]["wins"], 0)
        self.assertEqual(r["global"]["losses"], 1)
        self.assertEqual(r["descartes"]["ID_DUPLICADO_O_VACIO"], 2)

    def test_direccion_invalida_no_se_acepta(self):
        r = evaluar([{**fila(1), "direccion": "ninguna"}])
        self.assertEqual(r["resueltas_validas"], 0)
        self.assertEqual(r["descartes"]["DIRECCION_INVALIDA"], 1)

    def test_no_confunde_bloques_de_dias_distintos(self):
        # 5 jornadas; 20 senales por dia; cuatro jornadas con 60% y
        # una con 55%. El total cumple 60% si se mira solo la primera
        # parte, pero no puede declararse constancia multijornada.
        filas = []
        for dia in range(5):
            for i in range(20):
                n = dia * 20 + i
                registro = fila(n, "WIN" if i < (12 if dia < 4 else 11) else "LOSS")
                registro["vela_entrada_from"] = str(
                    1700000000 + dia * 86400 + i * 60
                )
                filas.append(registro)
        r = evaluar(filas)
        self.assertEqual(r["jornadas_utc"], 5)
        self.assertEqual(r["jornadas_con_bloque_20"], 5)
        self.assertEqual(len(r["bloques_completos_20_por_dia_utc"]), 5)
        self.assertTrue(r["evidencia_minima_constancia"])
        self.assertFalse(r["constancia_sombra_60_observada"])
        self.assertEqual(
            sum(g["cumple_60_pct"] for g in r["bloques_completos_20_por_dia_utc"]),
            4,
        )
        self.assertFalse(r["autoriza_operaciones"])

    def test_60_en_cada_jornada_sigue_siendo_solo_hipotetico(self):
        filas = []
        for dia in range(5):
            for i in range(20):
                registro = fila(dia * 20 + i, "WIN" if i < 12 else "LOSS")
                registro["vela_entrada_from"] = str(
                    1700000000 + dia * 86400 + i * 60
                )
                filas.append(registro)
        r = evaluar(filas)
        self.assertTrue(r["constancia_sombra_60_observada"])
        self.assertFalse(r["rentabilidad_demostrada"])
        self.assertFalse(r["autoriza_operaciones"])
        self.assertIsNone(r["pnl_broker"])

    def test_jornadas_cortas_no_desaparecen_del_criterio(self):
        filas = []
        for dia in range(5):
            cantidad = 20 if dia < 3 else 1
            for i in range(cantidad):
                registro = fila(100 * dia + i,
                                "WIN" if dia < 3 and i < 12 else "LOSS")
                registro["vela_entrada_from"] = str(
                    1700000000 + dia * 86400 + i * 60
                )
                filas.append(registro)
        r = evaluar(filas)
        self.assertEqual(r["jornadas_utc"], 5)
        self.assertEqual(r["jornadas_con_bloque_20"], 3)
        self.assertFalse(r["cobertura_multijornada"])
        self.assertFalse(r["constancia_sombra_60_observada"])

    def test_colas_perdedoras_de_una_jornada_cuentan(self):
        filas = []
        for dia in range(5):
            for i in range(28):
                registro = fila(dia * 100 + i,
                                "WIN" if i < 12 else "LOSS")
                registro["vela_entrada_from"] = str(
                    1700000000 + dia * 86400 + i * 60
                )
                filas.append(registro)
        r = evaluar(filas)
        self.assertEqual(r["jornadas_con_bloque_20"], 5)
        self.assertTrue(r["cobertura_multijornada"])
        self.assertTrue(all(
            b["cumple_60_pct"] for b in r["bloques_completos_20_por_dia_utc"]
        ))
        self.assertFalse(r["constancia_sombra_60_observada"])
        self.assertTrue(all(
            not d["cumple_60_pct"] for d in r["por_dia_utc"]
        ))

    def test_sin_datos_no_declara_60_constante(self):
        r = evaluar([])
        self.assertIsNone(r["global"]["winrate_pct"])
        self.assertFalse(r["todos_bloques_20_cumplen_60"])
        self.assertFalse(r["autoriza_operaciones"])


if __name__ == "__main__":
    unittest.main()
