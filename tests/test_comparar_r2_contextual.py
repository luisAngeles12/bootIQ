import json
import unittest
from unittest.mock import patch
from comparar_r2_contextual import context, compare_window
from motor_confirmacion import decidir_confirmacion


def fixture(mode="DIRECTA", critical=False, rupture=False):
    inputs={"modo_entrada_setup":mode,"estado_operativo_setup":"DIRECTA",
            "requiere_ruptura_setup":rupture,"requiere_confirmacion_setup":False,
            "riesgo_estructural_critico_setup":critical,"riesgo_protocolo":None}
    row={"confirmacion_sombra_inputs":json.dumps(inputs),"direccion":"call",
         "protocolo_sugerido":"PROTOCOLO_SWEEP","subtipo_setup":"SWEEP_RUPTURA_CONFIRMABLE",
         "calidad_mercado":"NORMAL","estado_tendencia":"ALCISTA_NORMAL"}
    d=decidir_confirmacion(inputs)
    for k in ("nivel","accion","razon","indice","usa_riesgo_legacy"):
        row["confirmacion_sombra_"+k]=str(d[k])
    prices=[(10,11,9,10)]*3+[(10,11,9,10),(10,11,8,11),(11,14,10.9,14),(14,15,13,15)]
    candles=[dict(zip(("open","max","min","close"),p),**{"from":420+60*i}) for i,p in enumerate(prices)]
    return candles,row


class ContextualTest(unittest.TestCase):
    def test_wait_two(self):
        _,r=fixture()
        self.assertEqual(context(r)[2],2)

    def test_wait_three(self):
        _,r=fixture("ESPERAR_RUPTURA",rupture=True)
        self.assertEqual(context(r)[2],3)

    def test_invalid_diagnostic(self):
        _,r=fixture()
        r["confirmacion_sombra_nivel"]="BAJO"
        with self.assertRaisesRegex(ValueError,"DIAGNOSTIC_MISMATCH"):
            context(r)

    def test_missing_context(self):
        _,r=fixture()
        d=json.loads(r["confirmacion_sombra_inputs"])
        del d["estado_operativo_setup"]
        r["confirmacion_sombra_inputs"]=json.dumps(d)
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_CONTEXT"):
            context(r)

    def test_blocked_setup(self):
        v,r=fixture("NO_OPERAR")
        self.assertEqual(compare_window(v,r)[2],"STRUCTURAL_CANCEL")

    def test_critical_setup(self):
        v,r=fixture(critical=True)
        self.assertEqual(compare_window(v,r)[2],"STRUCTURAL_CANCEL")

    def test_dirty_market(self):
        v,r=fixture()
        r["calidad_mercado"]="SUCIO"
        self.assertEqual(compare_window(v,r)[2],"QUALITY_EXCLUDED")

    def test_r2_respects_wait(self):
        v,r=fixture()
        self.assertIsNone(compare_window(v,r)[1])
        v,r=fixture("ESPERAR_RUPTURA",rupture=True)
        self.assertEqual(compare_window(v,r)[1],5)

    def test_prefix_has_no_actual_future_candle(self):
        v,r=fixture("ESPERAR_RUPTURA",rupture=True)
        with patch("comparar_r2_contextual._protocolo_sweep",return_value=(None,"WAIT")) as fn:
            compare_window(v,r)
            self.assertEqual(fn.call_count,3)
            for j,call in enumerate(fn.call_args_list,3):
                candles=call.args[0]
                self.assertEqual(candles[:-1],v[:j+1])
                self.assertEqual(candles[-1]["max"],v[j]["close"])
                self.assertEqual(candles[-1]["min"],v[j]["close"])

    def test_retroactive_confirmation_rejected(self):
        v,r=fixture()
        with patch("comparar_r2_contextual._protocolo_sweep",side_effect=[(None,"WAIT"),(3,"OLD")]):
            with self.assertRaisesRegex(ValueError,"NON_CAUSAL_CONFIRMATION"):
                compare_window(v,r)


if __name__=="__main__":
    unittest.main()
