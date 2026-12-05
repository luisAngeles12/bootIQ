import unittest
from unittest.mock import patch

import motor_protocolos


class MotorProtocolosCausalTests(unittest.TestCase):
    def setUp(self):
        self.velas = [
            {
                "from": index * 60,
                "open": 100.0,
                "close": 100.0,
                "max": 101.0,
                "min": 99.0,
            }
            for index in range(6)
        ]

    def test_sweep_uses_earliest_valid_confirmation(self):
        for subtipo in (
            "sweep_ruptura_confirmable",
            "sweep_generico",
        ):
            with self.subTest(subtipo=subtipo):
                senal = {
                    "direccion": "call",
                    "subtipo_setup": subtipo,
                    "accion_confirmacion_ia": "esperar_2",
                }

                with patch.object(
                    motor_protocolos,
                    "_ruptura_micro",
                    side_effect=lambda velas, idx, direccion: idx in (1, 2),
                ), patch.object(
                    motor_protocolos,
                    "_impulso",
                    side_effect=lambda vela, direccion: vela["from"] == 120,
                ):
                    idx_entrada, motivo = (
                        motor_protocolos._protocolo_sweep(
                            self.velas,
                            0,
                            senal,
                        )
                    )

                self.assertEqual(idx_entrada, 1)
                self.assertIn("MEDIA", motivo)

    def test_sweep_exhaustion_does_not_skip_earlier_breakout(self):
        senal = {
            "direccion": "call",
            "subtipo_setup": "sweep_con_rechazo_agotamiento",
            "accion_confirmacion_ia": "esperar_2",
        }

        with patch.object(
            motor_protocolos,
            "_ruptura_micro",
            side_effect=lambda velas, idx, direccion: idx == 1,
        ), patch.object(
            motor_protocolos,
            "_impulso",
            side_effect=lambda vela, direccion: vela["from"] in (60, 120),
        ), patch.object(
            motor_protocolos,
            "_rechazo",
            side_effect=lambda vela, direccion: vela["from"] == 120,
        ):
            idx_entrada, motivo = motor_protocolos._protocolo_sweep(
                self.velas,
                0,
                senal,
            )

        self.assertEqual(idx_entrada, 1)
        self.assertIn("RUPTURA_IMPULSO", motivo)

    def test_orchestrator_returns_first_sweep_confirmation(self):
        senal = {
            "direccion": "call",
            "protocolo_sugerido": "protocolo_sweep",
            "subtipo_setup": "sweep_ruptura_confirmable",
            "accion_confirmacion_ia": "esperar_2",
        }

        with patch.object(
            motor_protocolos,
            "_riesgo_cancelacion",
            return_value=(False, ""),
        ), patch.object(
            motor_protocolos,
            "decidir_confirmacion",
            return_value={
                "indice": 2,
                "nivel": "ALTO",
                "accion": "ESPERAR_2",
                "razon": "test",
            },
        ), patch.object(
            motor_protocolos,
            "_ruptura_micro",
            side_effect=lambda velas, idx, direccion: idx in (1, 2),
        ), patch.object(
            motor_protocolos,
            "_impulso",
            side_effect=lambda vela, direccion: vela["from"] == 120,
        ):
            idx_entrada, motivo = (
                motor_protocolos.buscar_entrada_confirmada(
                    self.velas,
                    0,
                    senal,
                )
            )

        self.assertEqual(idx_entrada, 1)
        self.assertIn("MEDIA", motivo)
        self.assertEqual(
            senal["auditoria_protocolo_idx_entrada"],
            1,
        )

    def test_choch_uses_earliest_valid_confirmation(self):
        senal = {
            "direccion": "call",
            "subtipo_setup": "choch_generico",
            "accion_confirmacion_ia": "esperar_3",
        }

        with patch.object(
            motor_protocolos,
            "_ruptura_micro",
            side_effect=lambda velas, idx, direccion: idx == 3,
        ), patch.object(
            motor_protocolos,
            "_impulso",
            side_effect=lambda vela, direccion: vela["from"] in (120, 180),
        ), patch.object(
            motor_protocolos,
            "_pullback_recuperado",
            side_effect=lambda velas, idx, direccion: idx == 2,
        ):
            idx_entrada, motivo = motor_protocolos._protocolo_choch(
                self.velas,
                0,
                senal,
            )

        self.assertEqual(idx_entrada, 2)
        self.assertIn("PULLBACK", motivo)

    def test_sombra_ruptura_usa_primera_confirmacion_completa(self):
        self.velas[1]["close"] = 100.0
        self.velas[2]["open"] = 100.0
        self.velas[2]["close"] = 101.0
        senal = {
            "direccion": "call",
            "accion_confirmacion_ia": "esperar_3",
        }

        with patch.object(
            motor_protocolos,
            "_ruptura_micro",
            side_effect=lambda velas, idx, direccion: idx in (1, 3),
        ), patch.object(
            motor_protocolos,
            "_ruptura_estructural_confirmada",
            return_value=True,
        ), patch.object(
            motor_protocolos,
            "_impulso",
            side_effect=lambda vela, direccion: vela["from"] == 180,
        ):
            idx_entrada, motivo = (
                motor_protocolos._protocolo_ruptura_resistencia(
                    self.velas,
                    0,
                    senal,
                )
            )

        self.assertEqual(idx_entrada, 2)
        self.assertIn("CONTINUIDAD", motivo)


if __name__ == "__main__":
    unittest.main()
