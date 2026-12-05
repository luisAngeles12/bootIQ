"""Pruebas locales del descargador; no conectan al broker."""
import ast
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call

from descargar_velas_backtest_practice import (
    descargar_velas,
    guardar_dataset,
    longitud_maxima_racha,
    preparar_velas,
)


def candles(count, start=0, step=60):
    return [
        {
            "from": start + i * step,
            "open": 100.0,
            "close": 100.5,
            "max": 101.0,
            "min": 99.0,
            "volume": 1,
        }
        for i in range(count)
    ]


class DescargarVelasPracticeTests(unittest.TestCase):
    def test_prepara_velas_cerradas_en_orden_y_omite_la_abierta(self):
        datos = candles(4)
        datos.reverse()
        velas = preparar_velas(datos, "USDINR-OTC", endtime=180)
        self.assertEqual([v["from"] for v in velas], [0, 60, 120])
        self.assertEqual(velas[0]["activo"], "USDINR-OTC")

    def test_descargar_exige_practice_antes_de_pedir_velas(self):
        iq = Mock()
        iq.get_balance_mode.return_value = "REAL"
        with self.assertRaisesRegex(RuntimeError, "PRACTICE"):
            descargar_velas(iq, "USDINR-OTC", 300)
        iq.get_candles.assert_not_called()

    def test_descarga_normaliza_respuesta_historica_cerrada(self):
        iq = Mock()
        iq.get_balance_mode.return_value = "PRACTICE"
        iq.get_server_timestamp.return_value = 12000.75
        iq.get_candles.return_value = candles(200)
        velas, endtime = descargar_velas(iq, "USDINR-OTC", 200)
        self.assertEqual(len(velas), 200)
        self.assertEqual(endtime, 12000)
        iq.get_candles.assert_called_once_with(
            "USDINR-OTC", 60, 200, 12000
        )

    def test_descarga_pagina_hasta_completar_cantidad_solicitada(self):
        iq = Mock()
        iq.get_balance_mode.return_value = "PRACTICE"
        iq.get_server_timestamp.return_value = 200000
        primera_pagina = candles(1000, start=100000)
        pagina_anterior = candles(201, start=88000)
        iq.get_candles.side_effect = [
            primera_pagina,
            pagina_anterior,
        ]

        velas, endtime = descargar_velas(iq, "USDINR-OTC", 1200)

        self.assertEqual(len(velas), 1200)
        self.assertEqual(endtime, 200000)
        self.assertEqual(velas[0]["from"], 88000)
        self.assertEqual(velas[-1]["from"], 159940)
        self.assertEqual(longitud_maxima_racha(velas), 1200)
        self.assertEqual(
            iq.get_candles.call_args_list,
            [
                call(
                    "USDINR-OTC", 60, 1000, 200000
                ),
                call(
                    "USDINR-OTC", 60, 201, 100000
                ),
            ],
        )

    def test_descarga_falla_si_el_historial_no_cubre_la_cantidad(self):
        iq = Mock()
        iq.get_balance_mode.return_value = "PRACTICE"
        iq.get_server_timestamp.return_value = 30000
        iq.get_candles.side_effect = [
            candles(199, start=10000),
            [],
        ]

        with self.assertRaisesRegex(
            RuntimeError,
            "HISTORIAL_INSUFICIENTE_PARA_CANTIDAD_SOLICITADA",
        ):
            descargar_velas(iq, "USDINR-OTC", 200)

        self.assertEqual(iq.get_candles.call_count, 2)

    def test_descargar_rechaza_captura_con_racha_insuficiente(self):
        iq = Mock()
        iq.get_balance_mode.return_value = "PRACTICE"
        iq.get_server_timestamp.return_value = 30000
        iq.get_candles.return_value = candles(200, step=120)
        with self.assertRaisesRegex(RuntimeError, "HISTORIAL_INSUFICIENTE"):
            descargar_velas(iq, "USDINR-OTC", 200)

    def test_rechaza_ohlc_incoherente_y_timestamps_duplicados(self):
        incoherente = candles(1)
        incoherente[0]["min"] = 100.25
        with self.assertRaisesRegex(ValueError, "OHLC_INCOHERENTE"):
            preparar_velas(incoherente, "USDINR-OTC", 60)

        duplicadas = candles(2)
        duplicadas[1]["from"] = duplicadas[0]["from"]
        with self.assertRaisesRegex(ValueError, "DUPLICADO"):
            preparar_velas(duplicadas, "USDINR-OTC", 120)

    def test_racha_continua_se_reinicia_en_huecos(self):
        velas = [
            {"from": 0},
            {"from": 60},
            {"from": 180},
            {"from": 240},
            {"from": 300},
        ]
        self.assertEqual(longitud_maxima_racha(velas), 3)

    def test_guarda_formato_backtest_y_no_sobrescribe(self):
        velas = preparar_velas(candles(200), "USDINR-OTC", 12000)
        with tempfile.TemporaryDirectory() as temp:
            ruta = guardar_dataset(velas, temp, "turbo")
            with ruta.open(encoding="utf-8", newline="") as archivo:
                lector = csv.DictReader(archivo)
                filas = list(lector)
                self.assertEqual(
                    lector.fieldnames,
                    ["tipo", "activo", "from", "open", "close",
                     "max", "min", "volume"],
                )
            self.assertEqual(len(filas), 200)
            import backtest_bot_real
            leidas = backtest_bot_real.leer_csv_velas(str(ruta))
            self.assertEqual(len(leidas), 200)
            self.assertEqual(leidas[0]["from"], 0)
            with self.assertRaises(FileExistsError):
                guardar_dataset(velas, temp, "turbo")

    def test_descargador_no_contiene_ruta_de_ordenes(self):
        ruta = Path(__file__).resolve().parents[1] / (
            "descargar_velas_backtest_practice.py"
        )
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        llamadas_buy = [
            nodo for nodo in ast.walk(arbol)
            if isinstance(nodo, ast.Call)
            and isinstance(nodo.func, ast.Attribute)
            and nodo.func.attr in {"buy", "buy_digital_spot_v2"}
        ]
        self.assertEqual(llamadas_buy, [])
        imports_operativos = [
            nodo for nodo in ast.walk(arbol)
            if isinstance(nodo, (ast.Import, ast.ImportFrom))
            and any(
                alias.name in {"bot", "operaciones"}
                for alias in nodo.names
            )
        ]
        self.assertEqual(imports_operativos, [])


if __name__ == "__main__":
    unittest.main()
