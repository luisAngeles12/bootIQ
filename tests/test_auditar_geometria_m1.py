import unittest
from auditar_geometria_m1 import features, audit


def candles():
    return {("A", 60*i): (10.0, 12.0, 9.0, 11.0)
            for i in range(1, 12)}


class GeometryTest(unittest.TestCase):
    def test_geometry(self):
        x = features(candles(), "A", 720, "CALL")
        self.assertAlmostEqual(x["body_fraction"], 1/3)
        self.assertAlmostEqual(x["upper_wick_fraction"], 1/3)
        self.assertAlmostEqual(x["lower_wick_fraction"], 1/3)
        self.assertAlmostEqual(x["directional_close_position"], 2/3)
        self.assertEqual(x["relative_range_10"], 1)

    def test_direction(self):
        c = candles()
        c[("A",660)] = (11,14,10,13)
        a = features(c,"A",720,"CALL")
        b = features(c,"A",720,"PUT")
        self.assertAlmostEqual(a["directional_close_position"] + b["directional_close_position"], 1)
        for k in ("directional_return_3","directional_return_10"):
            self.assertAlmostEqual(a[k],-b[k])

    def test_future_invariance(self):
        c = candles()
        a = features(c,"A",720,"CALL")
        c[("A",720)] = (100,200,50,150)
        self.assertEqual(a,features(c,"A",720,"CALL"))

    def test_gap(self):
        c = candles()
        del c[("A",300)]
        self.assertIsNone(features(c,"A",720,"CALL"))

    def test_zero_range(self):
        c = {k:(10,10,10,10) for k in candles()}
        x = features(c,"A",720,"CALL")
        self.assertIsNone(x["body_fraction"])
        self.assertIsNone(x["relative_range_10"])

    def test_invalid_direction(self):
        with self.assertRaises(ValueError):
            features(candles(),"A",720,"UNKNOWN")

    def test_audit_quality_and_missing_history(self):
        rows = [dict(fecha_senal=str(t),activo="A",direccion="CALL",
                     resultado_hipotetico="WIN",calidad_mercado=q)
                for t,q in ((60,"NORMAL"),(720,"LIMPIO"),(780,"SUCIO"))]
        result = audit(rows,candles())
        self.assertEqual(result["signals"],3)
        self.assertEqual(result["missing_history"],1)
        self.assertEqual(result["features"]["body_fraction"]["n"],1)
        self.assertIsNone(result["features"]["body_fraction"]["auc_raw"])


if __name__ == "__main__":
    unittest.main()
