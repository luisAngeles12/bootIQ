"""Characterization tests for current protocol geometry, not proposed trading rules."""
import unittest
import motor_protocolos as mp


class RejectionImpulseGeometryTest(unittest.TestCase):
    def test_valid_ohlc_grid_both_directions(self):
        checked = 0
        rejection = 0
        impulse = 0
        for body in range(1,21):
            for lower in range(41):
                for upper in range(41):
                    for direction in ("call","put"):
                        o,c = (100,100+body) if direction=="call" else (100+body,100)
                        candle = {"open":o,"close":c,"min":min(o,c)-lower,
                                  "max":max(o,c)+upper}
                        r = mp._rechazo(candle,direction)
                        i = mp._impulso(candle,direction)
                        rejection += bool(r)
                        impulse += bool(i)
                        checked += 1
                        self.assertFalse(r and i,(candle,direction))
        self.assertEqual(checked,67240)
        self.assertGreater(rejection,0)
        self.assertGreater(impulse,0)

    def test_rejection_boundary_both_directions(self):
        for direction,candle in (
            ("call",{"open":113,"close":123,"min":100,"max":123}),
            ("put",{"open":110,"close":100,"min":100,"max":123}),
        ):
            self.assertTrue(mp._rechazo(candle,direction))
            self.assertFalse(mp._impulso(candle,direction))
            self.assertAlmostEqual(mp._info_vela(candle)["fuerza"],10/23)

    def test_impulse_boundary_both_directions(self):
        for direction,candle in (
            ("call",{"open":121,"close":150,"min":100,"max":150}),
            ("put",{"open":129,"close":100,"min":100,"max":150}),
        ):
            self.assertTrue(mp._impulso(candle,direction))
            self.assertFalse(mp._rechazo(candle,direction))

    def test_generic_cannot_confirm_rejection_or_impulse_alone(self):
        history=[{"open":100,"close":100,"min":99,"max":101} for _ in range(3)]
        candles=history+[
            {"open":113,"close":123,"min":100,"max":123},
            {"open":123,"close":152,"min":102,"max":152},
            {"open":152,"close":152,"min":152,"max":152},
            {"open":152,"close":152,"min":152,"max":152},
        ]
        result,_=mp._protocolo_generico(candles,2,{"direccion":"call","accion_confirmacion_ia":"ESPERAR_3"})
        self.assertIsNone(result)


if __name__=="__main__":
    unittest.main()
