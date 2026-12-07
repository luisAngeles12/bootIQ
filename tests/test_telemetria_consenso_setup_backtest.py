"""Regression offline for neutral diagnostics and CSV export contract."""
import ast
import unittest
from pathlib import Path
from unittest.mock import patch
import motor_consenso as mc
import motor_setup as ms

ROOT = Path(__file__).resolve().parents[1]
FIELDS = (
    "consenso_diagnostico", "nivel_consenso_diagnostico",
    "ajuste_consenso_diagnostico", "razones_consenso_diagnostico",
    "consenso_operativo_activo", "nivel_setup_diagnostico",
    "estado_setup_diagnostico", "confianza_setup_diagnostico",
    "setup_puntuacion_contextual_operativa",
)


class TelemetriaRegresion(unittest.TestCase):
    def test_consenso_neutro_con_diagnostico_variable(self):
        s = {"direccion": "call", "patron": "CHOCH alcista"}
        with patch.object(mc, "CONSENSO_OPERATIVO_ACTIVO", False):
            a = mc.aplicar_consenso_senal(dict(s), {"pa_direccion": "CALL", "direccion_tendencia": "ALCISTA"})
            b = mc.aplicar_consenso_senal(dict(s), {"pa_direccion": "PUT", "direccion_tendencia": "BAJISTA"})
        for x in (a, b):
            self.assertEqual(x["consenso"], 50.0)
            self.assertEqual(x["ajuste_consenso"], 0)
            self.assertFalse(x["consenso_operativo_activo"])
            self.assertNotEqual(x["nivel_consenso_diagnostico"], "ERROR")
        self.assertGreater(a["consenso_diagnostico"], b["consenso_diagnostico"])

    def test_setup_neutro_con_diagnostico_variable(self):
        with patch.object(ms, "SETUP_PUNTUACION_CONTEXTUAL_OPERATIVA", False):
            with patch.object(ms, "calcular_confianza_setup_por_capas", side_effect=[(82, ["a"]), (32, ["b"])]):
                a = ms.clasificar_setup({"direccion": "call"})
                b = ms.clasificar_setup({"direccion": "call"})
        for x in (a, b):
            self.assertEqual(x["confianza_setup"], 50.0)
            self.assertEqual(x["nivel_setup"], "MEDIO")
            self.assertFalse(x["setup_puntuacion_contextual_operativa"])
        self.assertEqual(a["confianza_setup_diagnostico"], 82)
        self.assertEqual(b["confianza_setup_diagnostico"], 32)
        self.assertNotEqual(a["nivel_setup_diagnostico"], b["nivel_setup_diagnostico"])

    def test_campos_en_registro_y_csv(self):
        tree = ast.parse((ROOT / "backtest_bot_real.py").read_text(encoding="utf-8-sig"))
        funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        row = funcs["crear_registro_resultado"]
        writer = funcs["guardar_resultados"]
        keys = {k.value for n in ast.walk(row) if isinstance(n, ast.Dict)
                for k in n.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
        campos = next(n.value for n in ast.walk(writer) if isinstance(n, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "campos" for t in n.targets))
        header = ast.literal_eval(campos)
        for k in FIELDS:
            self.assertIn(k, keys)
            self.assertEqual(header.count(k), 1)


if __name__ == "__main__":
    unittest.main()
