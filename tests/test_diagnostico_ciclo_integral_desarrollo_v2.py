import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import diagnostico_ciclo_integral_v2 as d

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"diagnostic"
        self.ns=1796860800*10**9
        self.config=patch.dict(sys.modules,{"config":SimpleNamespace(MODO_CUENTA="PRACTICE")})
        self.config.start()
        self.addCleanup(self.config.stop)
        lock=patch.object(d,"DEFAULT_LOCK",Path(tmp.name)/"pilot.lock")
        lock.start()
        self.addCleanup(lock.stop)

    def test_real_refused(self):
        with patch.dict(sys.modules,{"config":SimpleNamespace(MODO_CUENTA="REAL")}), patch.object(d,"cycle") as cycle:
            with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
                d.diagnostic(self.root)
            cycle.assert_not_called()

    def test_existing_root_refused(self):
        self.root.mkdir()
        with patch.object(d,"cycle") as cycle:
            with self.assertRaisesRegex(ValueError,"NEW_DIAGNOSTIC_ROOT_REQUIRED"):
                d.diagnostic(self.root)
            cycle.assert_not_called()

    def test_short_remaining_refuses_supervisor(self):
        def cycle(root,plan,**kwargs):
            report=kwargs["synthetic_supervisor"](root,{"deadline_ns":self.ns+419*10**9})
            self.assertEqual(report["status"],"STOP_INSUFFICIENT_DIAGNOSTIC_TIME")
            return {"status":"SYNTHETIC_REJECTED"}
        with patch.object(d.time,"time_ns",return_value=self.ns), patch.object(d,"cycle",side_effect=cycle), patch.object(d,"supervise") as sup:
            result=d.diagnostic(self.root)
            sup.assert_not_called()
        self.assertEqual(result["status"],"DIAGNOSTIC_NOT_ACCEPTED")
        self.assertFalse(result["authorizes_collection"])

    def test_bounded_supervisor(self):
        def cycle(root,plan,**kwargs):
            self.assertEqual(plan.count,1)
            self.assertEqual(plan.max_attempts,1)
            kwargs["synthetic_supervisor"](root,{"deadline_ns":self.ns+450*10**9})
            return {"status":"SYNTHETIC_REJECTED"}
        with patch.object(d.time,"time_ns",return_value=self.ns), patch.object(d,"cycle",side_effect=cycle), patch.object(d,"supervise") as sup:
            d.diagnostic(self.root)
            sup.assert_called_once_with(self.root,300,attempts=1,total_timeout=440)

    def test_success_reports_coverage_without_authorization(self):
        def cycle(root,plan,**kwargs):
            (root/"block_0000"/("supervisor_"+"a"*32)/"attempt_01"/("pilot_"+"b"*32)).mkdir(parents=True)
            return {"status":"SYNTHETIC_RECORDED"}
        with patch.object(d.time,"time_ns",return_value=self.ns), patch.object(d,"cycle",side_effect=cycle), patch.object(d,"inspect_coverage",return_value={"sufficient":False}) as coverage:
            result=d.diagnostic(self.root)
            coverage.assert_called_once()
        self.assertEqual(result["status"],"INTEGRAL_DIAGNOSTIC_VERIFIED")
        self.assertFalse(result["coverage_certified"])
        self.assertFalse(result["authorizes_collection"])
        self.assertFalse(result["authorizes_trades"])
        self.assertFalse(result["authorizes_learning"])
        self.assertTrue(result["evaluation_sealed"])

    def test_extended_duration_budget(self):
        def cycle(root,plan,**kwargs):
            kwargs["synthetic_supervisor"](root,{"deadline_ns":self.ns+900*10**9,"seconds":840})
            return {"status":"SYNTHETIC_REJECTED"}
        with patch.object(d.time,"time_ns",return_value=self.ns), patch.object(d,"cycle",side_effect=cycle), patch.object(d,"supervise") as sup:
            d.diagnostic(self.root,seconds=780)
            sup.assert_called_once_with(self.root,780,attempts=1,total_timeout=890)

    def test_extended_duration_refuses_late_start(self):
        def cycle(root,plan,**kwargs):
            r=kwargs["synthetic_supervisor"](root,{"deadline_ns":self.ns+869*10**9,"seconds":809})
            self.assertEqual(r["status"],"STOP_INSUFFICIENT_DIAGNOSTIC_TIME")
            return {"status":"SYNTHETIC_REJECTED"}
        with patch.object(d.time,"time_ns",return_value=self.ns), patch.object(d,"cycle",side_effect=cycle), patch.object(d,"supervise") as sup:
            d.diagnostic(self.root,seconds=780)
            sup.assert_not_called()

    def test_extended_duration_refuses_small_budget(self):
        def cycle(root,plan,**kwargs):
            r=kwargs["synthetic_supervisor"](root,{"deadline_ns":self.ns+900*10**9,"seconds":779})
            self.assertEqual(r["status"],"STOP_INSUFFICIENT_DIAGNOSTIC_TIME")
            return {"status":"SYNTHETIC_REJECTED"}
        with patch.object(d.time,"time_ns",return_value=self.ns), patch.object(d,"cycle",side_effect=cycle), patch.object(d,"supervise") as sup:
            d.diagnostic(self.root,seconds=780)
            sup.assert_not_called()

    def test_invalid_duration(self):
        with self.assertRaisesRegex(ValueError,"INVALID_DIAGNOSTIC_DURATION"):
            d.diagnostic(self.root,seconds=900)

if __name__=="__main__":
    unittest.main()
