"""Regresion: fechas nuevas de apertura se persisten en UTC con zona.

Inspeccion AST sin importar el modulo de broker ni ejecutar operaciones.
"""
import ast
import unittest
from pathlib import Path


class FechaRegistroAperturaUTCTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arbol = ast.parse(
            (Path(__file__).resolve().parent / "operaciones.py").read_text(encoding="utf-8")
        )

    def test_fecha_y_marca_utc_comparten_un_instante(self):
        llamadas = [
            n for n in ast.walk(self.arbol)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "guardar_historial"
            and n.args and isinstance(n.args[0], ast.Dict)
        ]
        self.assertEqual(len(llamadas), 1)
        diccionario = llamadas[0].args[0]
        pares = {k.value: v for k, v in zip(diccionario.keys, diccionario.values)
                 if isinstance(k, ast.Constant) and isinstance(k.value, str)}
        for campo in ("fecha", "fecha_apertura_registro_local_utc"):
            self.assertIn(campo, pares)
            self.assertIsInstance(pares[campo], ast.Name)
            self.assertEqual(pares[campo].id, "fecha_registro_utc")

    def test_marca_es_isoformat_datetime_now_utc(self):
        asignaciones = [
            n for n in ast.walk(self.arbol)
            if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "fecha_registro_utc"
                    for t in n.targets)
        ]
        self.assertEqual(len(asignaciones), 1)
        expresion = ast.unparse(asignaciones[0].value)
        self.assertEqual(expresion, "datetime.now(timezone.utc).isoformat()")


if __name__ == "__main__":
    unittest.main()
