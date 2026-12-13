"""Offline regression checks for explicit extended passive capture."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from recibir_intravela_v2 import validate_duration, capture
from piloto_intravela_v2 import run
from recursos_disco_intravela_v2 import DiskBudget

class ExtendedTests(unittest.TestCase):
    def setUp(self):
        self.options=dict(extended=True,compression_level=6,disk_budget=DiskBudget())

    def test_default_limits(self):
        validate_duration(10)
        validate_duration(900)
        with self.assertRaisesRegex(ValueError,"INVALID_DURATION"):
            validate_duration(901)

    def test_extended_limits(self):
        for n in (901,1500,3600):
            validate_duration(n,**self.options)
        for n in (9,3601,True,3600.0):
            with self.assertRaisesRegex(ValueError,"INVALID_DURATION"):
                validate_duration(n,**self.options)

    def test_required_guards(self):
        for options in (dict(extended=True),dict(self.options,compression_level=None),
                        dict(self.options,disk_budget=None),dict(self.options,compression_level=10)):
            with self.assertRaisesRegex(ValueError,"EXTENDED_REQUIRES"):
                validate_duration(3600,**options)

    def test_real_blocked_receiver(self):
        iq=SimpleNamespace(get_balance_mode=lambda:"REAL")
        with self.assertRaisesRegex(RuntimeError,"PRACTICE_CAPTURE_REQUIRED"):
            capture(iq,None,"s",3600,**self.options)

    def test_real_blocked_pilot(self):
        iq=SimpleNamespace(get_balance_mode=lambda:"REAL")
        with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
            run(iq,None,3600,**self.options)

    def test_resume_rejected_before_connection(self):
        from piloto_intravela_v2 import main
        with patch("sys.argv",["pilot","--extended","--seconds","3600",
                              "--gzip-level","6","--resume-root","x",
                              "--resume-index","1","--resume-sha256","x"]):
            with self.assertRaisesRegex(ValueError,"EXTENDED_RESUME_FORBIDDEN"):
                main()

if __name__=="__main__":
    unittest.main()
