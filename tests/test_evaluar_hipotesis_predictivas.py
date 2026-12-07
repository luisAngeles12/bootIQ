import unittest
from evaluar_hipotesis_predictivas import evaluate


def row(i=0, **kw):
    return dict({"fecha_senal": str(1795919220 + 60*i), "activo": "EURUSD-OTC",
                 "direccion": "put", "prioridad": "4",
                 "accion_precio": "PUT_SOPORTE_CERCA_SIN_RUPTURA",
                 "a_favor_tendencia": "True", "resultado_hipotetico": "WIN",
                 "calidad_mercado": "NORMAL"}, **kw)


class TestHypotheses(unittest.TestCase):
    def test_union_counts_overlap_once(self):
        m = evaluate([row()])["models"]
        self.assertEqual([m[k]["n"] for k in ("base","A","B","C","union")], [1,1,1,0,1])

    def test_call_and_unselected(self):
        m = evaluate([row(direccion="call", accion_precio="CALL_ZONA_NEUTRA", prioridad="2"),
                      row(1, a_favor_tendencia="False", prioridad="2")])["models"]
        self.assertEqual(m["C"]["n"], 1)
        self.assertEqual(m["union"]["n"], 1)
        self.assertEqual(m["base"]["n"], 2)

    def test_dirty_excluded(self):
        m = evaluate([row(calidad_mercado="SUCIO"), row(1, calidad_mercado="CAOTICO")])["models"]
        self.assertEqual(m["union"]["n"], 0)

    def test_bad_input(self):
        for rows in ([row(),row()], [{}], [row(a_favor_tendencia="maybe")],
                     [row(resultado_hipotetico="unknown")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                evaluate(rows)
        with self.assertRaises(ValueError):
            evaluate([], payout=0)

    def test_chronological_blocks(self):
        rows = [row(i, resultado_hipotetico="WIN" if i<12 else "LOSS") for i in range(21)]
        m = evaluate(reversed(rows))["models"]["union"]
        self.assertEqual(m["blocks20_pass"], 1)
        self.assertEqual(m["complete_blocks20"][0]["wins"], 12)
        self.assertAlmostEqual(m["complete_blocks20"][0]["pnl_units"], 1.96)
        self.assertEqual(m["remainder"]["losses"], 1)
        self.assertEqual(evaluate(rows, payout=.5)["models"]["union"]["blocks20_pass"], 0)

    def test_draw_refund_assumption(self):
        m = evaluate([row(resultado_hipotetico="DRAW"), row(1)])["models"]["union"]
        self.assertEqual(m["draws"], 1)
        self.assertEqual(m["wr"], 100)
        self.assertEqual(m["pnl_units"], .83)


if __name__ == "__main__":
    unittest.main()
