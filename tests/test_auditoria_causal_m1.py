import unittest
from auditoria_causal_m1 import auditar


def row(t, activo="A", resultado="WIN"):
    return {"fecha_senal": str(t), "activo": activo,
            "resultado_hipotetico": resultado}


class AuditoriaCausalTest(unittest.TestCase):
    def test_strict_cutoff(self):
        out = auditar([row(60), row(120), row(180), row(240)])
        self.assertEqual([r["muestra"] for r in out], [0, 0, 1, 2])
        self.assertEqual(out[-1]["max_resultado_conocido"], 180)

    def test_simultaneous_and_order(self):
        rows = [row(180, "B"), row(60), row(180, "A"), row(120)]
        out = auditar(rows)
        self.assertEqual(out, auditar(reversed(rows)))
        self.assertEqual([r["muestra"] for r in out], [0, 0, 1, 1])

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "REGISTRO_DUPLICADO"):
            auditar([row(60), row(60, "a")])

    def test_invalid_dates(self):
        for t in (0, -60, 61, "nan", "1.0", 253402300800):
            with self.subTest(t=t), self.assertRaises(ValueError):
                auditar([row(t)])

    def test_invalid_result(self):
        with self.assertRaisesRegex(ValueError, "RESULTADO_INVALIDO"):
            auditar([row(60, resultado="PENDING")])

    def test_future_label_does_not_change_prior_snapshots(self):
        rows = [row(60), row(120), row(180)]
        self.assertEqual(auditar(rows), auditar(rows[:2] + [row(180, resultado="LOSS")]))

    def test_empty(self):
        self.assertEqual(auditar([]), [])


if __name__ == "__main__":
    unittest.main()
