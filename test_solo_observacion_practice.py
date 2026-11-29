"""El modo de observacion debe fallar cerrado antes de cualquier buy IQ."""
import ast
import os
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parent


class SoloObservacionPracticeTests(unittest.TestCase):
    def test_guardia_en_apertura_bloquea_antes_de_toda_api(self):
        arbol = ast.parse((BASE / "operaciones.py").read_text(encoding="utf-8"))
        funcion = next(n for n in arbol.body if isinstance(n, ast.FunctionDef)
                       and n.name == "abrir_operacion")
        # Extraer SOLO la barrera de entrada. No importar IQ ni credenciales.
        primera = funcion.body[0]
        self.assertIsInstance(primera, ast.Import)
        self.assertEqual([n.name for n in primera.names], ["os"])
        guardia = funcion.body[1]
        self.assertIsInstance(guardia, ast.If)
        self.assertIsInstance(guardia.body[-1], ast.Return)
        self.assertIs(guardia.body[-1].value.value, False)
        mini = ast.Module(body=[ast.FunctionDef(
            name="apertura_segura", args=funcion.args, body=[primera, guardia],
            decorator_list=[], returns=None, type_comment=None)], type_ignores=[])
        ast.fix_missing_locations(mini)
        alcance = {}
        exec(compile(mini, "<guardia_sombra>", "exec"), alcance)
        with patch.dict(os.environ, {"BOOTIQ_SOLO_OBSERVACION": "1"}):
            self.assertFalse(alcance["apertura_segura"]({"cerebro_unico_decision": "OPERAR"}))

    def test_bot_excluye_pendientes_y_directas_en_observacion(self):
        fuente = (BASE / "bot.py").read_text(encoding="utf-8")
        self.assertIn('if os.getenv("BOOTIQ_SOLO_OBSERVACION") != "1":\n'
                      '            procesar_senales_pendientes(', fuente)
        arbol = ast.parse(fuente)
        main = next(n for n in arbol.body if isinstance(n, ast.FunctionDef)
                    and n.name == "main")
        guardias = [
            n for n in ast.walk(main)
            if isinstance(n, ast.If)
            and "BOOTIQ_SOLO_OBSERVACION" in ast.unparse(n.test)
            and "==" in ast.unparse(n.test)
        ]
        self.assertTrue(any(any(isinstance(x, ast.Continue) for x in n.body)
                            for n in guardias))
        guardia = next(n for n in guardias
                       if any(isinstance(x, ast.Continue) for x in n.body))
        llamadas = [
            n for n in ast.walk(main)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id == "abrir_operacion"
        ]
        self.assertTrue(llamadas)
        self.assertLess(guardia.lineno, min(n.lineno for n in llamadas))


if __name__ == "__main__":
    unittest.main()
