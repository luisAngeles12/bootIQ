import unittest
from diagnosticar_walk_forward_m1 import auc, diagnose, summary


def row(t, label="WIN", quality="NORMAL", asset="A"):
    return dict(fecha_senal=str(t), activo=asset, resultado_hipotetico=label,
                patron="CHOCH", direccion="call", tipo_mercado="TENDENCIA",
                estado_tendencia="ALCISTA", accion_precio="CALL_ZONA_NEUTRA",
                calidad_mercado=quality)


class DiagnosticsTest(unittest.TestCase):
    def test_auc_perfect_and_inverse(self):
        self.assertEqual(auc([(.1,0),(.9,1)]), 1)
        self.assertEqual(auc([(.9,0),(.1,1)]), 0)

    def test_auc_ties_and_undefined(self):
        self.assertEqual(auc([(.5,0),(.5,1)]), .5)
        self.assertIsNone(auc([(.5,1)]))
        self.assertIsNone(auc([]))

    def test_calibration(self):
        report = diagnose([row(60), row(120,"LOSS")])
        for model in report["diagnostics_eligible"].values():
            self.assertEqual(model["ece"], 0)
            self.assertEqual(model["auc"], .5)
            self.assertEqual(model["calibration"][0]["n"], 2)

    def test_quality_exclusion(self):
        report = diagnose([row(60), row(120,quality="SUCIO"),
                           row(180,quality="CAOTICO"), row(240,quality="LIMPIO")])
        self.assertEqual(report["all_signals"], 4)
        self.assertEqual(report["eligible_signals"], 2)

    def test_pnl_and_empty(self):
        self.assertAlmostEqual(summary([{"label":"WIN"},{"label":"LOSS"}], .83)["pnl_units"], -.17)
        self.assertIsNone(summary([], .83)["winrate"])
        self.assertEqual(diagnose([])["eligible_signals"], 0)

    def test_blocks_and_remainder(self):
        rows = [row(60*i) for i in range(1,25)]
        report = diagnose(rows)
        cut = report["diagnostics_eligible"]["M0"]["fixed_cutoffs"]["0.55"]
        self.assertEqual(cut["n"], 22)
        self.assertEqual(cut["blocks_pass"], 1)
        self.assertEqual(cut["remainder"]["n"], 2)
        self.assertEqual(sum(d["n"] for d in cut["by_day_utc"].values()), 22)
        self.assertEqual(sum(d["n"] for d in cut["by_asset"].values()), 22)

    def test_invalid_payout(self):
        for p in (0, -1, 2, float("nan")):
            with self.subTest(p=p), self.assertRaises(ValueError):
                diagnose([], p)

    def test_order_invariance(self):
        rows = [row(60),row(120,"LOSS"),row(180)]
        self.assertEqual(diagnose(rows), diagnose(reversed(rows)))


if __name__ == "__main__":
    unittest.main()
