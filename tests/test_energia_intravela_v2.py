import unittest
from unittest.mock import Mock
from energia_intravela_v2 import prevent_idle_sleep, ES_CONTINUOUS, ES_SYSTEM_REQUIRED

class EnergyTests(unittest.TestCase):
    def test_windows_scope(self):
        fn=Mock(return_value=ES_CONTINUOUS)
        with prevent_idle_sleep(True,platform="win32",setter=fn) as active:
            self.assertTrue(active)
            fn.assert_called_once_with(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        self.assertEqual([c.args[0] for c in fn.call_args_list],
                         [ES_CONTINUOUS | ES_SYSTEM_REQUIRED,ES_CONTINUOUS])

    def test_exception_cleanup(self):
        fn=Mock(return_value=ES_CONTINUOUS)
        with self.assertRaisesRegex(ValueError,"capture"):
            with prevent_idle_sleep(True,platform="win32",setter=fn):
                raise ValueError("capture")
        fn.assert_called_with(ES_CONTINUOUS)

    def test_disabled_or_non_windows(self):
        fn=Mock()
        for enabled,platform in ((False,"win32"),(True,"linux")):
            with prevent_idle_sleep(enabled,platform=platform,setter=fn) as active:
                self.assertFalse(active)
        fn.assert_not_called()

    def test_request_failure(self):
        fn=Mock(return_value=0)
        with self.assertRaisesRegex(RuntimeError,"SLEEP_PREVENTION_FAILED"):
            with prevent_idle_sleep(True,platform="win32",setter=fn):
                self.fail("capture must not start")

    def test_release_failure(self):
        fn=Mock(side_effect=[ES_CONTINUOUS,0])
        with self.assertRaisesRegex(RuntimeError,"SLEEP_PREVENTION_RELEASE_FAILED"):
            with prevent_idle_sleep(True,platform="win32",setter=fn):
                pass
