import unittest
from copy import deepcopy
from unittest.mock import patch
import auditar_confirmacion_causal as audit
import motor_protocolos as mp


def fixtures():
    prices = [(10,10,11,9),(10,10,11,9),(10,10,11,9),
              (10,12,12.1,9.9),(12,12,12.1,11.9),
              (12,12,12.1,11.9),(12,12,12.1,11.9)]
    candles = [dict(zip(("open","close","max","min"),p), **{"from":60*(i+1)})
               for i,p in enumerate(prices)]
    signal = {"cerebro_unico_decision":"OPERAR_CON_PROTOCOLO",
              "vela_detectada":3,"direccion":"call",
              "protocolo_sugerido":"protocolo_continuacion",
              "accion_confirmacion_ia":"ESPERAR_3"}
    return candles,signal


class CausalConfirmationTest(unittest.TestCase):
    def test_real_continuation_with_isolated_auxiliaries(self):
        candles,signal=fixtures()
        original=deepcopy((candles,signal))
        # Real technical continuation and real LIVE wrapper.
        # Isolate auxiliary risk and confirmation decisions in this fixture.
        with patch.object(mp,"evaluar_riesgo_protocolo",return_value={}), \
             patch.object(mp,"decidir_confirmacion",return_value={"accion":"ESPERAR_3"}), \
             patch.object(mp,"_riesgo_cancelacion",return_value=(False,"")), \
             patch.object(mp,"_evaluar_referencia_estructural_sombra",return_value=None):
            result=audit.audit(candles,2,signal)
        self.assertEqual(result["first_prefix_entry"],3)
        self.assertEqual(result["full_entry"],3)
        self.assertEqual(result["violations"],[])
        self.assertEqual((candles,signal),original)

    def test_unauthorized(self):
        c,s=fixtures()
        s["cerebro_unico_decision"]="NO_OPERAR"
        with self.assertRaisesRegex(ValueError,"NOT_AUTHORIZED_PROTOCOL"):
            audit.audit(c,2,s)

    def test_gap(self):
        c,s=fixtures()
        c[4]["from"]+=60
        with self.assertRaisesRegex(ValueError,"DISCONTINUOUS_M1"):
            audit.audit(c,2,s)

    def test_invalid_ohlc(self):
        c,s=fixtures()
        c[4]["max"]=1
        with self.assertRaisesRegex(ValueError,"INVALID_OHLC"):
            audit.audit(c,2,s)

    def test_timestamp(self):
        c,s=fixtures()
        s["vela_detectada"]=99
        with self.assertRaisesRegex(ValueError,"SIGNAL_TIME_MISMATCH"):
            audit.audit(c,2,s)

    def test_insufficient_window(self):
        c,s=fixtures()
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_WINDOW"):
            audit.audit(c[:-1],2,s)

    def test_future_only_confirmation_is_flagged(self):
        c,s=fixtures()
        with patch.object(audit,"buscar_entrada_confirmada",return_value=(4,"TEST")), \
             patch.object(audit,"evaluar_protocolo_live_sombra",
                          return_value={"estado":"ESPERAR","idx_entrada":None}):
            result=audit.audit(c,2,s)
        self.assertIn("PREFIX_FULL_MISMATCH",result["violations"])

    def test_changed_confirmation_is_flagged(self):
        c,s=fixtures()
        trace=[{"estado":"ESPERAR","idx_entrada":None},
               {"estado":"CONFIRMADA","idx_entrada":3},
               {"estado":"CONFIRMACION_PASADA","idx_entrada":4},
               {"estado":"CONFIRMACION_PASADA","idx_entrada":3}]
        with patch.object(audit,"buscar_entrada_confirmada",return_value=(3,"TEST")), \
             patch.object(audit,"evaluar_protocolo_live_sombra",side_effect=trace):
            result=audit.audit(c,2,s)
        self.assertIn("CONFIRMATION_CHANGED",result["violations"])


if __name__ == "__main__":
    unittest.main()
