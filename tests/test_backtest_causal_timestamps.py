import unittest

import backtest_bot_real


class BacktestCausalTimestampsTests(unittest.TestCase):
    def setUp(self):
        self.velas = [
            {
                "from": 600,
                "open": 100.0,
                "close": 101.0,
                "max": 102.0,
                "min": 99.0,
            },
            {
                "from": 660,
                "open": 101.0,
                "close": 100.0,
                "max": 102.0,
                "min": 99.0,
            },
            {
                "from": 720,
                "open": 100.0,
                "close": 102.0,
                "max": 103.0,
                "min": 99.0,
            },
        ]

    def test_signal_and_entry_dates_mark_close_availability(self):
        registro = backtest_bot_real.crear_registro_resultado(
            {"direccion": "call"},
            self.velas,
            idx=0,
            idx_entrada=1,
            motivo_ejecucion="TEST",
            estado_operacion="OPERADA_PROTOCOLO",
        )

        self.assertEqual(registro["fecha_senal"], 660)
        self.assertEqual(registro["fecha"], 720)
        self.assertEqual(registro["precio_entrada"], 100.0)
        self.assertEqual(registro["precio_cierre"], 102.0)

    def test_close_timestamp_helper_uses_candle_duration(self):
        self.assertEqual(
            backtest_bot_real._timestamp_disponible_cierre(
                self.velas,
                2,
            ),
            780,
        )


if __name__ == "__main__":
    unittest.main()
