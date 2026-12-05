"""La meta 60%/20 nunca se acredita con un solo bloque ni sombra."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from validar_meta_20_practice import verificar


def fila(i, win, dia_base=0, modo="PRACTICE", fecha_naive=False):
    instante = datetime(2026, 11, 22, 12, tzinfo=timezone.utc) + timedelta(
        days=dia_base + i//20, minutes=i % 20)
    return {
        "fecha": instante.replace(tzinfo=None).isoformat()
                 if fecha_naive else instante.isoformat(),
        "modo_cuenta_configurado": modo,
        "estado": "CERRADA", "estado_operacion": "OPERADA_DIRECTA",
        "order_id": f"OID-{dia_base}-{i}",
        "direccion": "call",
        "resultado": "20.75" if win else "-25",
    }


def bloques(por_bloque):
    return [fila(i, i % 20 < w) for j, w in enumerate(por_bloque)
            for i in range(j*20, (j+1)*20)]


class Meta20PracticeTests(unittest.TestCase):
    def test_un_solo_bloque_perfecto_no_acredita_constancia(self):
        r = verificar(bloques([20]))
        self.assertEqual(len(r["bloques_completos"]), 1)
        self.assertTrue(r["bloques_completos"][0]["cumple_bloque"])
        self.assertFalse(r["evidencia_objetivo_60_por_bloques"])

    def test_tres_bloques_con_una_jornada_negativa_fallan(self):
        r = verificar(bloques([16, 11, 16]))
        self.assertFalse(r["bloques_completos"][1]["cumple_bloque"])
        self.assertFalse(r["evidencia_objetivo_60_por_bloques"])

    def test_tres_bloques_independientes_positivos(self):
        r = verificar(bloques([16, 16, 16]))
        self.assertEqual(r["operaciones_prospectivas"], 60)
        self.assertEqual(r["dias_prospectivos"], 3)
        self.assertEqual(len(r["bloques_completos"]), 3)
        self.assertTrue(r["evidencia_objetivo_60_por_bloques"])
        self.assertFalse(r["autoriza_operaciones"])

    def test_gana_doce_pero_pnl_negativo(self):
        # Payout sintetico 5 frente a una perdida de 25.
        filas = bloques([12, 12, 12])
        for f in filas:
            if float(f["resultado"]) > 0:
                f["resultado"] = "5"
        r = verificar(filas)
        self.assertFalse(r["evidencia_objetivo_60_por_bloques"])
        self.assertTrue(all(not b["cumple_bloque"] for b in r["bloques_completos"]))

    def test_simultaneas_no_son_independientes(self):
        filas = bloques([16, 16, 16])
        filas[1]["fecha"] = filas[0]["fecha"]
        r = verificar(filas)
        self.assertEqual(r["bloques_completos"][0]["minutos_distintos"], 19)
        self.assertFalse(r["evidencia_objetivo_60_por_bloques"])

    def test_no_acepta_operaciones_antes_de_corte_o_sin_modo(self):
        filas = bloques([16, 16, 16])
        filas[0]["fecha"] = "2026-11-21T12:00:00+00:00"
        filas[1]["modo_cuenta_configurado"] = ""
        r = verificar(filas)
        self.assertEqual(r["operaciones_prospectivas"], 58)
        self.assertFalse(r["evidencia_objetivo_60_por_bloques"])
        self.assertEqual(r["exclusiones_validacion"]["PREVIO_AL_CORTE"], 1)
        self.assertEqual(r["descartes_historial"]["NO_PRACTICE"], 1)

    def test_timezone_ingenua_no_acepta_resultados(self):
        filas = [fila(i, True, fecha_naive=True) for i in range(60)]
        r = verificar(filas)
        self.assertEqual(r["operaciones_prospectivas"], 0)
        self.assertEqual(r["exclusiones_validacion"]["FECHA_SIN_ZONA_HORARIA"], 60)
        self.assertFalse(r["evidencia_objetivo_60_por_bloques"])

    def test_metadatos_utc_no_sustituyen_fecha_ingenua(self):
        filas = [fila(i, True, fecha_naive=True) for i in range(60)]
        for f in filas:
            f["fecha_apertura_registro_local_utc"] = "2026-11-22T12:00:00+00:00"
            f["fecha_conciliacion_local_utc"] = "2026-11-22T12:02:00+00:00"
        r = verificar(filas)
        self.assertEqual(r["operaciones_prospectivas"], 0)
        d = r["diagnostico_fechas_complementarias_no_autorizantes"]
        self.assertEqual(d["fecha_apertura_registro_local_utc_UTC_VALIDO"], 60)
        self.assertEqual(d["fecha_conciliacion_local_utc_UTC_VALIDO"], 60)
        self.assertFalse(r["evidencia_objetivo_60_por_bloques"])

    def test_zonas_horarias_mixtas_fallan_cerrado(self):
        filas = bloques([16, 16, 16])
        filas[2]["fecha"] = "2026-11-22T12:02:00"
        with self.assertRaisesRegex(
            ValueError,
            "ZONAS_HORARIAS_NO_ORDENABLES",
        ):
            verificar(filas)

    def test_cli_reporta_zonas_mixtas_sin_certificar(self):
        filas = bloques([16, 16, 16])
        filas[2]["fecha"] = "2026-11-22T12:02:00"
        with tempfile.TemporaryDirectory() as temp:
            archivo = Path(temp) / "historial.csv"
            archivo.write_text(
                "fecha,modo_cuenta_configurado,estado,estado_operacion,"
                "order_id,direccion,resultado\n"
                + "".join(
                    "{fecha},{modo_cuenta_configurado},{estado},"
                    "{estado_operacion},{order_id},{direccion},{resultado}\n"
                    .format(**fila)
                    for fila in filas
                ),
                encoding="utf-8",
            )
            resultado = subprocess.run(
                [sys.executable, str(Path(__file__).with_name(
                    "validar_meta_20_practice.py"
                )), str(archivo)],
                capture_output=True,
                text=True,
                check=False,
            )
        reporte = json.loads(resultado.stdout)
        self.assertEqual(resultado.returncode, 2)
        self.assertEqual(reporte["estado"], "EVIDENCIA_NO_EVALUABLE")
        self.assertEqual(
            reporte["error"],
            "ZONAS_HORARIAS_NO_ORDENABLES",
        )
        self.assertFalse(reporte["evidencia_objetivo_60_por_bloques"])
        self.assertFalse(reporte["autoriza_operaciones"])
        self.assertNotIn("Traceback", resultado.stderr)

    def test_empates_y_no_cerradas_excluidos(self):
        filas = bloques([16, 16, 16])
        filas[0]["resultado"] = "0"
        filas[1]["estado"] = "ABIERTA"
        r = verificar(filas)
        self.assertEqual(r["operaciones_prospectivas"], 58)
        self.assertEqual(r["operaciones_sin_bloque_completo"], 18)
        self.assertFalse(r["evidencia_objetivo_60_por_bloques"])


if __name__ == "__main__":
    unittest.main()
