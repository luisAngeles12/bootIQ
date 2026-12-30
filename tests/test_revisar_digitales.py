import ast
import collections
import sys
import types
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import revisar_digitales_1min_practice as r


class Digitales(unittest.TestCase):
    def test_lee_los_dos_canales(self):
        a = {"prices": [{"strike": "SPT", "call": {"ask": 55}, "put": {"ask": None}}]}
        self.assertEqual(r.de_precios(a), [("SPT", 55.0, None)])
        b = {"quotes": [{"price": {"ask": "52"}, "symbols": ["doEURUSD201811111204PT1MCSPT"]},
                        {"price": {"ask": 30}, "symbols": ["doEURUSD201811111204PT1MP1135048"]}]}
        self.assertEqual(r.de_cotizaciones(b), [("SPT", 52.0, None), ("1.13505", None, 30.0)])

    def test_pago_y_margen(self):
        t = r.texto([("SPT", 55.0, 54.0), ("1.2", None, None)])
        self.assertEqual(len(t), 1)
        self.assertIn("82%", t[0])
        self.assertIn("margen  9.0", t[0])

    def test_consulta_completa_con_broker_simulado(self):
        api = types.SimpleNamespace(client_price_generated=None, instruments=None, enviados=[],
                                    instrument_quotes_generated_raw_data=collections.defaultdict(lambda: collections.defaultdict(dict)))
        def suscribir(n):
            api.client_price_generated = {"asset_id": n, "instrument_index": 7, "prices": []}
        api.subscribe_digital_price_splitter = suscribir
        api.unsubscribe_digital_price_splitter = lambda n: None
        api.unsubscribe_instrument_quites_generated = lambda a, p: None
        def enviar(nombre, msg):
            api.enviados.append(msg["name"])
            api.instruments = {"instruments": [{"index": 7, "period": 60}]}
        api.send_websocket_request = enviar
        rec, ins = r.consultar(types.SimpleNamespace(api=api, subscribe_strike_list=lambda a, p: None), "X", 1, .1)
        self.assertIn(("precios", 7), rec)
        self.assertEqual(r.periodos(ins), {7: 60})
        self.assertEqual(api.enviados, ["digital-option-instruments.get-instruments"])

    def test_lista_de_abiertas_y_respaldo(self):
        lista = {"underlying": [{"underlying": "EURUSD-op", "active_id": 1861, "schedule": [{"open": 10, "close": 20}]},
                                {"underlying": "GBPUSD-op", "active_id": 2, "schedule": [{"open": 30, "close": 40}]},
                                {"underlying": "USDJPY-op", "active_id": 3, "is_suspended": True, "schedule": [{"open": 10, "close": 20}]}]}
        self.assertEqual(r.elegir(r.abiertos(lista, 15), {"GBPUSD": 5}), {"EURUSD-op": 1861})
        self.assertEqual(r.elegir(r.abiertos(None, 15), {"GBPUSD": 5, "OTRO": 9}), {"GBPUSD": 5})

    def test_no_hay_ordenes(self):
        arbol = ast.parse((RAIZ / "revisar_digitales_1min_practice.py").read_text(encoding="utf8"))
        usados = {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
        self.assertFalse({x for x in usados if x.startswith(("buy", "place", "sell", "change_balance"))})


if __name__ == "__main__":
    unittest.main()
