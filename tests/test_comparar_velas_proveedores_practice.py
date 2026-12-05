"""Regresiones con velas sinteticas, sin broker."""
import unittest
from comparar_velas_proveedores_practice import comparar, indexar


def vela(t=1760000040, activo="EURUSD-OTC", cierre="1.2"):
    return {"activo": activo, "from": str(t), "open": "1.1",
            "max": "1.3", "min": "1.0", "close": cierre}


class CompararProveedoresTest(unittest.TestCase):
    def test_coincidencias_y_diferencias(self):
        a = [vela(), vela(1760000100)]
        b = [vela(cierre="1.0"), vela(1760000100)]
        r = comparar(a, b)
        g = r["por_activo"]["EURUSD-OTC"]
        self.assertEqual(g["comunes"], 2)
        self.assertEqual(g["ohlc_identicas"], 1)
        self.assertEqual(g["direccion_distinta"], 1)
        self.assertEqual(g["max_diferencia_absoluta_ohlc"]["close"], "0.2")
        self.assertFalse(r["equivalencia_broker_certificada"])
        self.assertFalse(r["autoriza_operaciones"])
        self.assertFalse(r["memoria_productiva_modificada"])

    def test_activos_distintos_no_se_comparan(self):
        r = comparar([vela()], [vela(activo="GBPUSD-OTC")])
        self.assertEqual(r["velas_comunes"], 0)
        self.assertIsNone(r["por_activo"]["EURUSD-OTC"]["max_diferencia_absoluta_ohlc"]["close"])

    def test_rechaza_duplicados(self):
        with self.assertRaisesRegex(ValueError, "VELA_DUPLICADA"):
            indexar([vela(), vela()])

    def test_rechaza_timestamp_desalineado(self):
        with self.assertRaisesRegex(ValueError, "IDENTIDAD_O_TIMESTAMP"):
            indexar([vela(1760000041)])

    def test_rechaza_ohlc_incoherente(self):
        with self.assertRaisesRegex(ValueError, "OHLC_INVALIDO"):
            indexar([vela(cierre="9")])

    def test_rechaza_no_finito(self):
        with self.assertRaisesRegex(ValueError, "OHLC_NO_FINITO"):
            indexar([vela(cierre="NaN")])

    def test_rechaza_vacio(self):
        with self.assertRaisesRegex(ValueError, "DATASET_VACIO"):
            indexar([])

    def test_coincidencia_decimal_y_alias_high_low(self):
        a = vela()
        b = dict(a, open="1.100", close="1.200")
        b["high"] = b.pop("max")
        b["low"] = b.pop("min")
        self.assertEqual(comparar([a], [b])["por_activo"]["EURUSD-OTC"]["ohlc_identicas"], 1)
