import unittest
from copy import deepcopy
from unittest.mock import patch
from auditar_confirmacion_causal import audit
import motor_protocolos as mp


def scenario(family, subtype="", direction="call", offset=1, wait=3, flat=False):
    prices = [(10,10,11,9)] * 7
    if not flat:
        prices[2+offset] = (10,12,12.1,9.9)
        if direction == "put":
            prices[2+offset] = (10,8,10.1,7.9)
        if family == "generico":
            # Rejection and impulse cannot coexist under current thresholds.
            prices[2+offset] = (10,11,11,8.6)
    candles = [dict(zip(("open","close","max","min"),p), **{"from":60*(i+1)})
               for i,p in enumerate(prices)]
    signal = {"cerebro_unico_decision":"OPERAR_CON_PROTOCOLO",
              "vela_detectada":3,"direccion":direction,
              "protocolo_sugerido":"protocolo_"+family,
              "subtipo_setup":subtype,"calidad_mercado":"NORMAL"}
    return candles,signal,wait


def replay(c,s,wait):
    with patch.object(mp,"evaluar_riesgo_protocolo",return_value={"riesgo":20}), \
         patch.object(mp,"decidir_confirmacion",return_value={"accion":"ESPERAR_"+str(wait),"nivel":"ALTO"}), \
         patch.object(mp,"_evaluar_referencia_estructural_sombra",return_value=None):
        return audit(c,2,s)


class MultiFamilyTest(unittest.TestCase):
    def test_positive_cases(self):
        for family,subtype,offset in [
            ("sweep","sweep_simple",1),
            ("choch","choch_con_pa_a_favor",1),
            ("choch","",2),
            ("pullback","pullback_continuacion_limpia",1),
            ("reaccion_zona","zona_rechazo_confirmado",1),
            ("continuacion","",1),
        ]:
            for direction in ("call","put"):
                with self.subTest(family=family,subtype=subtype,direction=direction):
                    c,s,w=scenario(family,subtype,direction,offset)
                    r=replay(c,s,w)
                    self.assertEqual(r["violations"],[])
                    self.assertEqual(r["first_prefix_entry"],2+offset)

    def test_flat_sentinels(self):
        for family in ("sweep","choch","pullback","reaccion_zona","continuacion","generico"):
            with self.subTest(family=family):
                c,s,w=scenario(family,flat=True)
                r=replay(c,s,w)
                self.assertIsNone(r["full_entry"])
                self.assertEqual(r["violations"],[])
                self.assertEqual(r["trace"][-1]["state"],"CANCELADA")

    def test_wait_two_excludes_third(self):
        c,s,w=scenario("continuacion",offset=3,wait=2)
        r=replay(c,s,w)
        self.assertIsNone(r["full_entry"])
        self.assertEqual(r["violations"],[])

    def test_wait_three_includes_third(self):
        c,s,w=scenario("continuacion",offset=3,wait=3)
        r=replay(c,s,w)
        self.assertEqual(r["first_prefix_entry"],5)
        self.assertEqual(r["violations"],[])

    def test_future_price_changes(self):
        c,s,w=scenario("continuacion")
        initial=replay(c,s,w)
        altered=deepcopy(c)
        altered[4].update(open=12,close=7,max=12,min=6)
        self.assertEqual(replay(altered,s,w)["first_prefix_entry"],initial["first_prefix_entry"])
        self.assertEqual(replay(altered,s,w)["violations"],[])

    def test_zone_without_break(self):
        c,s,w=scenario("reaccion_zona","zona_sin_ruptura")
        r=replay(c,s,w)
        self.assertIsNone(r["full_entry"])
        self.assertEqual(r["violations"],[])

    def test_exhausted_pullback(self):
        c,s,w=scenario("pullback","pullback_tendencia_agotada")
        r=replay(c,s,w)
        self.assertIsNone(r["full_entry"])
        self.assertEqual(r["violations"],[])

    def test_shadow_breakout_never_authorizes(self):
        c,s,w=scenario("ruptura_resistencia")
        with patch.object(mp,"_protocolo_ruptura_resistencia",return_value=(3,"SYNTHETIC_CONFIRMATION")):
            r=replay(c,s,w)
        self.assertIsNone(r["full_entry"])
        self.assertEqual(r["violations"],[])

    def test_generic_rejection_fixture(self):
        c,s,w=scenario("generico")
        self.assertTrue(mp._rechazo(c[3],"call"))
        self.assertFalse(mp._impulso(c[3],"call"))
        r=replay(c,s,w)
        self.assertIsNone(r["full_entry"])
        self.assertEqual(r["violations"],[])


if __name__=="__main__":
    unittest.main()
