import csv
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import backtest_bot_real as bt
from motor_confirmacion import decidir_confirmacion


FIELDS = ("estado_operativo_setup","requiere_ruptura_setup",
          "requiere_confirmacion_setup","riesgo_estructural_critico_setup",
          "confirmacion_sombra_nivel","confirmacion_sombra_accion",
          "confirmacion_sombra_indice","confirmacion_sombra_razon",
          "confirmacion_sombra_usa_riesgo_legacy","confirmacion_sombra_inputs")


def fixture():
    signal = {"activo":"TEST-OTC","direccion":"call","patron":"fixture",
              "cerebro_unico_decision":"NO_OPERAR",
              "modo_entrada_setup":"DIRECTA","estado_operativo_setup":"ESPERAR_RUPTURA",
              "requiere_ruptura_setup":True,"requiere_confirmacion_setup":False,
              "riesgo_estructural_critico_setup":False}
    candles = [{"from":600,"open":10,"close":10,"max":11,"min":9},
               {"from":660,"open":10,"close":11,"max":12,"min":9}]
    return signal,candles


def record(signal,candles):
    return bt.crear_registro_resultado(senal=signal,velas=candles,idx=0,
        idx_entrada=0,motivo_ejecucion="CANCELADA_CEREBRO_UNICO_NO_OPERAR",
        estado_operacion="CANCELADA_CEREBRO")


class ShadowConfirmationCSVTest(unittest.TestCase):
    def test_signal_unchanged(self):
        s,v=fixture()
        before=deepcopy((s,v))
        record(s,v)
        self.assertEqual((s,v),before)

    def test_cancellation_and_label(self):
        s,v=fixture()
        r=record(s,v)
        self.assertEqual(r["cerebro_unico_decision"],"NO_OPERAR")
        self.assertEqual(r["estado_operacion"],"CANCELADA_CEREBRO")
        self.assertEqual(r["resultado_hipotetico"],"WIN")

    def test_separate_official_diagnostic(self):
        s,v=fixture()
        r=record(s,v)
        self.assertEqual(r["nivel_confirmacion_ia"],"")
        self.assertEqual(r["accion_confirmacion_ia"],"")
        self.assertEqual(r["confirmacion_sombra_nivel"],"MEDIO")
        self.assertEqual(r["confirmacion_sombra_accion"],"ESPERAR_3")

    def test_reproduction(self):
        s,v=fixture()
        r=record(s,v)
        d=decidir_confirmacion(json.loads(r["confirmacion_sombra_inputs"]))
        for key in ("nivel","accion","indice","razon","usa_riesgo_legacy"):
            self.assertEqual(r["confirmacion_sombra_"+key],d[key])

    def test_missing_and_false_are_distinct(self):
        s,v=fixture()
        del s["requiere_ruptura_setup"]
        r=record(s,v)
        inputs=json.loads(r["confirmacion_sombra_inputs"])
        self.assertIsNone(inputs["requiere_ruptura_setup"])
        self.assertIs(inputs["requiere_confirmacion_setup"],False)

    def test_future_result_does_not_change_diagnostic(self):
        s,v=fixture()
        a=record(s,v)
        v[1].update(close=9,max=11,min=8)
        b=record(s,v)
        self.assertNotEqual(a["resultado_hipotetico"],b["resultado_hipotetico"])
        for k in FIELDS:
            self.assertEqual(a[k],b[k])

    def test_csv_roundtrip(self):
        s,v=fixture()
        r=record(s,v)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"shadow.csv"
            with patch.object(bt,"SALIDA",str(path)):
                bt.guardar_resultados([r])
            with path.open(encoding="utf-8",newline="") as f:
                reader=csv.DictReader(f)
                for k in FIELDS:
                    self.assertIn(k,reader.fieldnames)
                    self.assertEqual(reader.fieldnames.count(k),1)
                actual=next(reader)
            self.assertEqual(actual["estado_operacion"],"CANCELADA_CEREBRO")
            self.assertEqual(actual["confirmacion_sombra_accion"],"ESPERAR_3")
            self.assertEqual(json.loads(actual["confirmacion_sombra_inputs"]),
                             json.loads(r["confirmacion_sombra_inputs"]))


if __name__=="__main__":
    unittest.main()
