"""Regresiones aisladas de memoria V3 walk-forward PRACTICE."""
import unittest
from unittest.mock import patch

import evaluar_memoria_walk_forward_practice as wf


def row(day, k, pnl):
    return {
        "order_id": str(day*1000+k), "fecha": f"2026-11-{day:02d} 12:00:00",
        "estado": "CERRADA", "estado_operacion": "OPERADA_DIRECTA",
        "modo_cuenta_configurado": "PRACTICE", "resultado": str(pnl),
        "direccion": "CALL", "patron": "CHOCH alcista",
        "tipo_mercado": "TENDENCIA_ALCISTA",
    }


def rows():
    return [row(day, k, 20.75 if k % 2 else -25)
            for day in range(10, 20) for k in range(10)]


class WalkForwardV3Test(unittest.TestCase):
    def test_legacy_practice_431_y_modernas_101_particion_sin_fuga(self):
        # Recrea las cantidades auditadas, sin usar CSV personal en CI.
        # 431 antiguas (cuatro empates) + 101 con PRACTICE explicito.
        distribucion = {10: 127, 11: 108, 12: 89, 13: 42, 14: 65,
                        16: 29, 17: 52, 18: 20}
        registros = []
        indice = 0
        for dia, cantidad in distribucion.items():
            for k in range(cantidad):
                indice += 1
                r = row(dia, k, 20.75 if k % 2 else -25)
                r["order_id"] = str(14400000000 + indice)
                if dia <= 14:
                    r["modo_cuenta_configurado"] = ""
                    r["origen_autoridad"] = "BOOTSTRAP_PRACTICE_SIN_HISTORIAL"
                    if dia == 10 and k < 4:
                        r["resultado"] = "0"
                registros.append(r)
        registros.append({
            **row(18, 999, -25),
            "order_id": "14500000001",
            "modo_cuenta_configurado": "REAL",
        })
        previo = [dict(fila) for fila in registros]
        r = wf.evaluar_walk_forward(registros)
        self.assertEqual(registros, previo)
        self.assertEqual(r["dias_disponibles"], 8)
        self.assertEqual(r["dias_test_evaluados"], 7)
        self.assertEqual(r["baseline_dias_test"]["n"], 405)
        self.assertEqual(r["descartes"]["LEGADO_PRACTICE_DECLARADO_INCLUIDO"], 427)
        self.assertEqual(r["descartes"]["EMPATE"], 4)
        self.assertEqual(r["descartes"]["NO_PRACTICE"], 1)
        self.assertEqual(r["cortes"][0]["dia_test"], "2026-11-11")
        self.assertEqual(
            r["cortes"][0]["train_por_procedencia"],
            {"USUARIO_DECLARADO_LEGADO_SIN_MODO": 123}
        )
        self.assertEqual(
            r["cortes"][-1]["test_por_procedencia"],
            {"CSV_MODO_PRACTICE": 20}
        )
        for corte in r["cortes"]:
            self.assertEqual(
                sum(corte["train_por_procedencia"].values()),
                corte["train_n"]
            )
            self.assertEqual(
                sum(corte["test_por_procedencia"].values()),
                corte["test"]["n"]
            )
        self.assertFalse(r["autoriza_operaciones"])
        self.assertFalse(r["memoria_productiva_modificada"])

    def test_dias_futuros_jamas_entrenan_al_dia_actual(self):
        registros = rows()
        llamados = []
        original = wf.mah.generar_aprendizaje_desde_resultados

        def auditor(resultados, **kwargs):
            valores = list(resultados)
            llamado = len(valores)
            llamados.append(llamado)
            self.assertTrue(all(
                int(x["order_id"])//1000 < 10 + llamado//10
                for x in valores
            ))
            self.assertTrue(all(x["resultado"] in {"WIN", "LOSS"} for x in valores))
            return original(valores, **kwargs)

        with patch.object(wf.mah, "generar_aprendizaje_desde_resultados", side_effect=auditor):
            result = wf.evaluar_walk_forward(registros)
        self.assertEqual(llamados, [20,30,40,50,60,70,80,90])
        self.assertEqual(result["dias_test_evaluados"], 8)
        self.assertEqual(result["baseline_dias_test"]["n"], 80)
        self.assertFalse(result["autoriza_operaciones"])
        self.assertFalse(result["memoria_productiva_modificada"])

    def test_resultado_futuro_no_cambia_dias_test_anteriores(self):
        a = wf.evaluar_walk_forward(rows())
        changed = rows()
        for x in changed:
            if x["fecha"].startswith("2026-11-19"):
                x["resultado"] = "20.75"
        b = wf.evaluar_walk_forward(changed)
        self.assertEqual(a["cortes"][:-1], b["cortes"][:-1])
        self.assertNotEqual(a["cortes"][-1]["test"], b["cortes"][-1]["test"])

    def test_sin_datos_no_afirma_60(self):
        r = wf.evaluar_walk_forward([row(10,i,20) for i in range(30)])
        self.assertEqual(r["dias_test_evaluados"],0)
        self.assertFalse(r["supera_60_y_neto"])
        self.assertFalse(r["muestra_seleccion_suficiente"])

    def test_winrate_global_60_no_es_constancia_20(self):
        # Dos ventanas separadas de ganancia/perdida pueden dar 60% global
        # mientras una ventana intermedia rompe el objetivo.
        registros = [row(day,k,20.75) for day in range(10,12) for k in range(10)]
        registros += [row(day,k,-25 if 12 <= day <= 14 else 20.75)
                      for day in range(12,20) for k in range(10)]
        with patch.object(wf.mah, "evaluar_aprendizaje_historico", return_value={
            "fuente_probabilidad_principal": {"nivel": "FAMILIA", "clave": "FAMILIA|X"},
            "probabilidad_estimada": 70.0,
            "muestra_historica": 25,
        }):
            resultado = wf.evaluar_walk_forward(registros)
        self.assertGreaterEqual(resultado["seleccion_probabilidad_v3_diagnostica"]["winrate_pct"],60)
        self.assertGreater(resultado["seleccion_probabilidad_v3_diagnostica"]["neto"],0)
        self.assertGreater(resultado["ventanas_moviles_20_bajo_objetivo"],0)
        self.assertFalse(resultado["supera_60_y_neto"])

    def test_ventanas_favorables_son_observacion_no_permiso(self):
        registros = [row(day,k,20.75) for day in range(10,20) for k in range(10)]
        with patch.object(wf.mah, "evaluar_aprendizaje_historico", return_value={
            "fuente_probabilidad_principal": {"nivel": "FAMILIA", "clave": "FAMILIA|X"},
            "probabilidad_estimada": 70.0,
            "muestra_historica": 25,
        }):
            resultado = wf.evaluar_walk_forward(registros)
        self.assertTrue(resultado["consistencia_20_y_neto_observada"])
        self.assertEqual(resultado["ventanas_moviles_20_bajo_objetivo"],0)
        self.assertFalse(resultado["autoriza_operaciones"])

    def test_diagnostico_distingue_muestra_y_probabilidad(self):
        registros = rows()
        evaluaciones = iter(
            [
                {"fuente_probabilidad_principal": {"nivel": "FAMILIA", "clave": "X"},
                 "probabilidad_estimada": 54.0, "muestra_historica": 5},
                {"fuente_probabilidad_principal": {"nivel": "FAMILIA", "clave": "X"},
                 "probabilidad_estimada": 56.0, "muestra_historica": 5},
                {"fuente_probabilidad_principal": {"nivel": "FAMILIA", "clave": "X"},
                 "probabilidad_estimada": 54.0, "muestra_historica": 20},
                {"fuente_probabilidad_principal": {"nivel": "FAMILIA", "clave": "X"},
                 "probabilidad_estimada": 56.0, "muestra_historica": 20},
            ] * 20
        )
        with patch.object(wf.mah, "evaluar_aprendizaje_historico",
                          side_effect=lambda *args, **kw: next(evaluaciones)):
            r = wf.evaluar_walk_forward(registros)
        motivos = r["diagnostico_rechazos_v3"]["motivos_exclusivos"]
        self.assertEqual(motivos["PROBABILIDAD_Y_MUESTRA_INSUFICIENTES"], 20)
        self.assertEqual(motivos["SOLO_MUESTRA_INSUFICIENTE"], 20)
        self.assertEqual(motivos["SOLO_PROBABILIDAD_INSUFICIENTE"], 20)
        self.assertEqual(r["seleccion_probabilidad_v3_diagnostica"]["n"], 20)
        self.assertEqual(r["diagnostico_rechazos_v3"]["probabilidad_observada_pct"]["min"], 54.0)
        self.assertEqual(r["diagnostico_rechazos_v3"]["muestra_observada"]["max"], 20)
        self.assertEqual(sum(x["n"] for x in r["fuentes_principales_oos"]), 80)
        self.assertEqual(sum(x["n"] for x in r["fuentes_por_dia_oos"]), 80)
        self.assertTrue(all(
            0 <= x["brier_v3"] <= 1 and 0 <= x["brier_prior"] <= 1
            for x in r["fuentes_por_dia_oos"]
        ))
        self.assertEqual(
            set(x["dia_test"] for x in r["fuentes_por_dia_oos"]),
            set(x["dia_test"] for x in r["cortes"])
        )
        self.assertEqual(r["fuentes_principales_oos"][0]["nivel"], "FAMILIA")
        self.assertEqual(r["fuentes_principales_oos"][0]["n"], 80)
        self.assertEqual(
            r["fuentes_principales_oos"][0]["wins"] +
            r["fuentes_principales_oos"][0]["losses"], 80
        )

    def test_real_y_abiertas_no_entran_en_test(self):
        registros = rows() + [
            {**row(19,100,-25), "modo_cuenta_configurado":"REAL"},
            {**row(19,101,20), "estado":"ABIERTA"},
        ]
        result = wf.evaluar_walk_forward(registros)
        self.assertEqual(result["baseline_dias_test"]["n"],80)
        self.assertEqual(result["descartes"]["NO_PRACTICE"],1)
        self.assertEqual(result["descartes"]["NO_CERRADA"],1)



    @unittest.skipUnless(hasattr(__import__("time"), "tzset"), "tzset no disponible")
    def test_timestamp_train_reproducible_entre_zonas_del_host(self):
        import os
        import time

        registros = rows()[:30]
        zona_anterior = os.environ.get("TZ")
        capturas = []
        original = wf.mah.generar_aprendizaje_desde_resultados

        def capturar(resultados, **kwargs):
            datos = list(resultados)
            capturas.append([x["fecha"] for x in datos])
            return original(datos, **kwargs)

        try:
            for zona in ("UTC0", "AST4"):
                os.environ["TZ"] = zona
                time.tzset()
                with patch.object(wf.mah, "generar_aprendizaje_desde_resultados",
                                  side_effect=capturar):
                    wf.evaluar_walk_forward(registros)
        finally:
            if zona_anterior is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = zona_anterior
            time.tzset()
        self.assertEqual(len(capturas), 2)
        self.assertEqual(len(capturas[0]), 20)
        self.assertEqual(capturas[0], capturas[1])


    def test_fuente_incompleta_no_cuenta_como_prediccion(self):
        for fuente in (True, "X", {"clave": "X"}, {"nivel": "FAMILIA"}):
            with self.subTest(fuente=fuente), patch.object(
                wf.mah, "evaluar_aprendizaje_historico", return_value={
                    "fuente_probabilidad_principal": fuente,
                    "probabilidad_estimada": 90.0,
                    "muestra_historica": 100,
                }
            ):
                r = wf.evaluar_walk_forward(rows()[:30])
                self.assertEqual(r["seleccion_probabilidad_v3_diagnostica"]["n"], 0)
                self.assertIsNone(r["brier_v3"])
                self.assertEqual(r["diagnostico_rechazos_v3"]["motivos_exclusivos"],
                                 {"FUENTE_PRINCIPAL_INVALIDA": 10})

if __name__ == "__main__":
    unittest.main()
