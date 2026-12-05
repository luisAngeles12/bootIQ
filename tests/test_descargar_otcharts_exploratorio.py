"""Pruebas aisladas de captura externa; nunca llaman a la red."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import descargar_otcharts_exploratorio as d


def bar(t=1760000040):
    return dict(time=t, open=1.1, high=1.3, low=1.0, close=1.2)


class CapturaExternaTest(unittest.TestCase):
    def test_excluye_vela_abierta(self):
        filas = d.normalizar({"candles": [bar(), bar(1760000100)]},
                             "EURUSD-OTC", 1760000120)
        self.assertEqual(len(filas), 1)

    def test_solicitud_documentada_sin_red(self):
        def abrir(req, timeout):
            self.assertIn("venue=iq", req.full_url)
            self.assertIn("tf=60", req.full_url)
            self.assertEqual(req.get_header("Authorization"), "Bearer clave_sintetica")
            return io.BytesIO(b'{"candles":[{"time":1760000040,"open":1.10000000000000001,"high":1.3,"low":1,"close":1.2}]}')
        with patch.object(d.time, "time", return_value=1760000200):
            filas = d.descargar("EURUSD-OTC", 1, "clave_sintetica", abrir)
        self.assertEqual(filas[0]["open"], "1.10000000000000001")

    def test_clave_ausente_no_consulta(self):
        with self.assertRaisesRegex(ValueError, "FALTA_OTCHARTS"):
            d.descargar("EURUSD-OTC", 1, None)

    def test_respuesta_invalida(self):
        with self.assertRaisesRegex(ValueError, "RESPUESTA_CANDLES"):
            d.normalizar({}, "EURUSD-OTC", 1760000200)

    def test_guardado_procedencia_y_no_sobrescritura(self):
        filas = d.normalizar({"candles": [bar()]}, "EURUSD-OTC", 1760000200)
        with tempfile.TemporaryDirectory() as tmp:
            ruta = d.guardar(filas, tmp)
            meta = json.loads(ruta.with_suffix(".json").read_text())
            self.assertFalse(meta["autoriza_operaciones"])
            self.assertFalse(meta["equivalencia_broker_certificada"])
            self.assertEqual(meta["sha256"], d.hashlib.sha256(ruta.read_bytes()).hexdigest())
            with self.assertRaises(FileExistsError):
                d.guardar(filas, tmp)

    def test_limite_respuesta(self):
        def abrir(req, timeout):
            return io.BytesIO(b"x" * 4_000_001)
        with self.assertRaisesRegex(ValueError, "RESPUESTA_DEMASIADO_GRANDE"):
            d.descargar("EURUSD-OTC", 1, "clave_sintetica", abrir)
