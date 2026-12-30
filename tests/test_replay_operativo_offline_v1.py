import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import analizar_embudo_replay_v1 as embudo


def correr(codigo):
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(codigo)],
        cwd=RAIZ, capture_output=True, text=True,
    )


class ReplayOffline(unittest.TestCase):
    def test_broker_prohibido_y_modo_practice(self):
        r = correr("""
            import replay_operativo_offline_v1 as rp
            rp.aislar_broker()
            import conexion, config
            assert config.MODO_CUENTA == "PRACTICE"
            assert config.EMAIL == "" and config.PASSWORD == ""
            for f in (conexion.conectar, conexion.reconectar_iq):
                try:
                    f()
                except RuntimeError as e:
                    assert "BROKER_PROHIBIDO" in str(e)
                else:
                    raise SystemExit("broker accesible")
        """)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_rechaza_aislar_tarde(self):
        r = correr("""
            import sys, types
            sys.modules["conexion"] = types.ModuleType("conexion")
            import replay_operativo_offline_v1 as rp
            rp.aislar_broker()
        """)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("AISLAR_ANTES", r.stderr)


class Embudo(unittest.TestCase):
    def test_wilson_contiene_la_proporcion(self):
        lo, hi = embudo.wilson(60, 100)
        self.assertTrue(50 < lo < 60 < hi < 70)
        self.assertEqual(embudo.wilson(0, 0), (0.0, 0.0))

    def test_bloques_no_solapados_y_racha(self):
        bueno, malo = [1] * 12 + [-1] * 8, [1] * 11 + [-1] * 9
        self.assertEqual(embudo.bloques(bueno * 2 + malo + bueno + [1] * 5), (4, 3, 2))

    def test_empate_no_es_victoria_y_baja_el_ev(self):
        self.assertIn("n=     2", embudo.linea("x", [1, -1, 0], 0.85))
        self.assertIn("EV=-0.050", embudo.linea("x", [1, -1, 0], 0.85))


if __name__ == "__main__":
    unittest.main()
