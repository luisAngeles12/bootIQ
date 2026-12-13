import unittest

from reconciliar_resultados_intravela_v2 import resumen, _candle_close


class ReconcileIntravelaTests(unittest.TestCase):
    def test_summary(self):
        counter = {"WIN": 3, "LOSS": 2, "FLAT": 1}
        r = resumen(counter)
        self.assertEqual(r["WIN"], 3)
        self.assertEqual(r["WR"], 60.0)
        self.assertEqual(r["PNL83"], 0.49)
        self.assertEqual(r["PNL75"], 0.25)

    def test_candle_close_is_last_observed_value(self):
        rows = [
            {
                "quality": {"event_ns_candidate": 10},
                "payload": {
                    "value": 1.0,
                    "candles": {"1": {"from": 100, "to": 101, "open": 0.99,
                                      "max": 1.01, "min": 0.98}},
                },
            },
            {
                "quality": {"event_ns_candidate": 20},
                "payload": {
                    "value": 1.02,
                    "candles": {"1": {"from": 100, "to": 101, "open": 0.99,
                                      "max": 1.03, "min": 0.98}},
                },
            },
        ]
        c = _candle_close(rows)
        self.assertEqual(c["open"], 0.99)
        self.assertEqual(c["close"], 1.02)
        self.assertEqual(c["high"], 1.03)
        self.assertEqual(c["low"], 0.98)


if __name__ == "__main__":
    unittest.main()
