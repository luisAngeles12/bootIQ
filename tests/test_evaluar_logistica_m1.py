import unittest
from unittest.mock import patch
from evaluar_logistica_m1 import evaluate, fit, metrics, sigmoid, FEATURES


def sample(t, label="WIN", quality="NORMAL"):
    return dict(fecha_senal=str(t), activo="A", direccion="CALL",
                resultado_hipotetico=label, calidad_mercado=quality)


def geometry(candles, asset, t, direction):
    return {k: float(t % 180) for k in FEATURES}


class LogisticTest(unittest.TestCase):
    def test_fit_learns_synthetic_relation(self):
        history = [((float(i % 2),)*len(FEATURES), i % 2) for i in range(40)]
        predict = fit(history)
        self.assertGreater(predict((1.,)*len(FEATURES)), predict((0.,)*len(FEATURES)))

    def test_constant_features(self):
        x = (1.,)*len(FEATURES)
        p = fit([(x,0),(x,1)])(x)
        self.assertAlmostEqual(p,.5)

    @patch("evaluar_logistica_m1.MIN_TRAIN",2)
    @patch("evaluar_logistica_m1.features", side_effect=geometry)
    def test_strict_day_cutoff(self, mock):
        rows = [sample(60),sample(120,"LOSS"),sample(86340),sample(86400)]
        out,n = evaluate(rows,{})
        self.assertEqual(n,4)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0]["train_n"],2)
        self.assertEqual(out[0]["cutoff"],86400)

    @patch("evaluar_logistica_m1.MIN_TRAIN",2)
    @patch("evaluar_logistica_m1.features", side_effect=geometry)
    def test_same_day_labels_do_not_change_predictions(self,mock):
        rows = [sample(60),sample(120,"LOSS"),sample(86400),sample(86520)]
        a,_ = evaluate(rows,{})
        rows[2]["resultado_hipotetico"]="LOSS"
        b,_ = evaluate(reversed(rows),{})
        self.assertEqual([r["p"] for r in a],[r["p"] for r in b])
        self.assertEqual([r["base"] for r in a],[r["base"] for r in b])

    @patch("evaluar_logistica_m1.features", side_effect=geometry)
    def test_quality_and_warmup(self,mock):
        out,n = evaluate([sample(60),sample(120,quality="SUCIO")],{})
        self.assertEqual(n,1)
        self.assertEqual(out,[])

    def test_neutral_metrics(self):
        r = metrics([{"p":.5,"y":0},{"p":.5,"y":1}],"p")
        self.assertAlmostEqual(r["brier"],.25)
        self.assertAlmostEqual(r["log_loss"],.6931471805599453)
        self.assertEqual(r["auc"],.5)
        self.assertEqual(metrics([],"p"),{"n":0})

    def test_sigmoid_finite(self):
        self.assertTrue(0 < sigmoid(-1e9) < sigmoid(1e9) < 1)


if __name__ == "__main__":
    unittest.main()
