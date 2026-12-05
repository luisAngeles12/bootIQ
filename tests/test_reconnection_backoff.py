import unittest
from unittest.mock import Mock, patch

import conexion
import estado


class FakeFailedIQ:
    def __init__(self, reason):
        self.reason = reason
        self.attempts = 0

    def check_connect(self):
        return False

    def connect(self):
        self.attempts += 1
        return False, self.reason


class ReconnectionBackoffTests(unittest.TestCase):
    def setUp(self):
        self.original_iq = estado.Iq

    def tearDown(self):
        estado.Iq = self.original_iq

    def test_dns_failure_uses_progressive_wait_without_false_success(self):
        fake = FakeFailedIQ("[Errno 11001] getaddrinfo failed")
        estado.Iq = fake
        with patch.object(conexion.time, "sleep") as sleep:
            self.assertFalse(conexion.reconectar_iq(intentos=3))
        self.assertEqual(fake.attempts, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [2, 4])

    def test_other_failure_keeps_bounded_standard_wait(self):
        fake = FakeFailedIQ("SSID_PROFILE_TIMEOUT")
        estado.Iq = fake
        with patch.object(conexion.time, "sleep") as sleep:
            self.assertFalse(conexion.reconectar_iq(intentos=3))
        self.assertEqual(fake.attempts, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [2, 2])

    def test_initial_connect_uses_bounded_practice_reconnect(self):
        iq = Mock()
        iq.connect.return_value = (False, "SSID_PROFILE_TIMEOUT")
        iq.get_balance_mode.return_value = "PRACTICE"
        iq.get_balance.return_value = 100

        with patch.object(conexion, "IQ_Option", return_value=iq), patch.object(
            conexion, "reconectar_iq", return_value=True
        ) as reconnect, patch.object(
            conexion, "actualizar_activos_opcode", return_value=True
        ), patch.object(conexion.time, "sleep"):
            self.assertTrue(conexion.conectar())

        reconnect.assert_called_once_with(intentos=3, forzar=True)
        iq.change_balance.assert_called_once_with("PRACTICE")

    def test_initial_connect_stops_when_bounded_reconnect_fails(self):
        iq = Mock()
        iq.connect.return_value = (False, "SSID_PROFILE_TIMEOUT")

        with patch.object(conexion, "IQ_Option", return_value=iq), patch.object(
            conexion, "reconectar_iq", return_value=False
        ) as reconnect:
            with self.assertRaises(SystemExit):
                conexion.conectar()

        reconnect.assert_called_once_with(intentos=3, forzar=True)
        iq.get_balance.assert_not_called()


if __name__ == "__main__":
    unittest.main()
