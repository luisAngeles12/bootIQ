import unittest
from evaluar_walk_forward_m1 import evaluate, metrics


def row(t, label="WIN", asset="A", pattern="CHOCH", **extra):
    return dict(fecha_senal=str(t), activo=asset, resultado_hipotetico=label,
                patron=pattern, direccion="call", tipo_mercado="TENDENCIA",
                estado_tendencia="ALCISTA", accion_precio="CALL_ZONA_NEUTRA",
                **extra)


class WalkForwardTest(unittest.TestCase):
    def test_strict_cutoff_and_smoothing(self):
        out = evaluate([row(60), row(120, "LOSS"), row(180), row(240)])
        for model in ("M0", "M1", "M2"):
            self.assertEqual([r["n"][model] for r in out], [0, 0, 1, 2])
            self.assertEqual([r["prob"][model] for r in out], [.5, .5, 2/3, .5])

    def test_context_isolation(self):
        out = evaluate([row(60), row(180, pattern="PULLBACK")])
        self.assertEqual(out[-1]["n"], {"M0": 1, "M1": 0, "M2": 0, "M3": 0, "M4": 0})

    def test_simultaneous_and_order(self):
        rows = [row(180, asset="B"), row(60), row(180)]
        out = evaluate(rows)
        self.assertEqual(out, evaluate(reversed(rows)))
        self.assertEqual([r["n"]["M0"] for r in out], [0, 1, 1])

    def test_future_label_and_columns(self):
        a = [row(60), row(120), row(180, close_siguiente="999")]
        b = [row(60), row(120), row(180, "LOSS", close_siguiente="0")]
        self.assertEqual([r["prob"] for r in evaluate(a)],
                         [r["prob"] for r in evaluate(b)])

    def test_reject_draw_and_duplicate(self):
        with self.assertRaises(ValueError):
            evaluate([row(60, "DRAW")])
        with self.assertRaises(ValueError):
            evaluate([row(60), row(60)])

    def test_metrics(self):
        out = metrics(evaluate([row(60), row(120, "LOSS")]))
        for model in out.values():
            self.assertAlmostEqual(model["brier"], .25)
            self.assertAlmostEqual(model["log_loss"], .6931471805599453)
            self.assertEqual(model["cold_start"], 2)

    def test_hierarchical_fallback(self):
        out = evaluate([row(60), row(180, pattern="PULLBACK")])[-1]
        self.assertAlmostEqual(out["prob"]["M3"], 2/3)
        self.assertAlmostEqual(out["prob"]["M4"], 7/12)
        self.assertEqual(out["n"]["M3"], 0)

    def test_hierarchical_specific_update(self):
        out = evaluate([row(60), row(180)])[-1]
        p1 = (1 + 20 * (2/3)) / 21
        p2 = (1 + 20 * p1) / 21
        self.assertAlmostEqual(out["prob"]["M3"], p2)
        self.assertAlmostEqual(out["prob"]["M4"], (p2 + .5)/2)

    def test_hierarchical_neutral_shrinkage(self):
        out = evaluate([row(60, "LOSS"), row(180)])[-1]
        self.assertLess(out["prob"]["M3"], .5)
        self.assertGreater(out["prob"]["M4"], out["prob"]["M3"])
        self.assertLess(out["prob"]["M4"], .5)

    def test_missing_feature(self):
        r = row(60)
        del r["patron"]
        with self.assertRaises(KeyError):
            evaluate([r])


if __name__ == "__main__":
    unittest.main()
