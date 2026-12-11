import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
import diagnostico_incremental_heartbeat_v2 as d

class HeartbeatDiagnosticTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.start=1796860800
        self.ns=10**9
        self.clock=self.start*self.ns
        self.config=SimpleNamespace(MODO_CUENTA="PRACTICE")
        self.install(patch.dict(sys.modules,{"config":self.config}))
        self.install(patch.object(d,"DEFAULT_LOCK",Path(tmp.name)/"pilot.lock"))
        self.install(patch.object(d,"time",SimpleNamespace(
            time_ns=lambda:self.clock,monotonic=lambda:self.clock/self.ns,
            sleep=self.sleep)))
        self.engine=Mock()
        self.engine.step.side_effect=self.step
        self.engine.finalize.side_effect=self.finalize
        self.factory=self.install(patch.object(d,"ExperimentalCycle",return_value=self.engine))
        self.supervisor=self.install(patch.object(d,"supervise",side_effect=self.supervise))
        self.coverage=self.install(patch.object(d,"inspect_coverage",return_value={
            "sufficient":True,"evidence":{"records":10}}))
        self.index=0
        self.budget_seconds=840
        self.delay=0

    def install(self,p):
        value=p.start()
        self.addCleanup(p.stop)
        return value

    def sleep(self,seconds):
        self.clock+=round(seconds*self.ns)

    def step(self,*,now,usage,synthetic_supervisor):
        i=self.index
        begin=self.start+900*i
        block=self.root/f"block_{i:04d}"
        self.root.mkdir(exist_ok=True)
        self.clock+=self.delay*self.ns
        report=synthetic_supervisor(block,{"deadline_ns":(begin+900)*self.ns,
                                           "seconds":self.budget_seconds})
        if report["status"]!="ACCEPTED":
            raise ValueError("SUPERVISOR_REJECTED")
        self.index+=1
        return {"status":"EXPERIMENTAL_CYCLE_RECORDED","index":i,
                "summary":{"records":10*self.index,"verified_blocks":self.index}}

    def supervise(self,block,seconds,*,attempts,total_timeout):
        self.assertEqual(seconds,780)
        self.assertEqual(attempts,1)
        self.assertGreaterEqual(total_timeout,780)
        self.assertLessEqual(total_timeout,890)
        (block/"supervisor_test"/"attempt_01"/"pilot_test").mkdir(parents=True)
        self.clock+=795*self.ns
        return {"status":"ACCEPTED"}

    def finalize(self,now_ns):
        self.assertGreaterEqual(now_ns,(self.start+3600)*self.ns)
        return {"status":"EXPERIMENTAL_FINAL_VERIFIED",
                "summary":{"verified_blocks":4,"records":40}}

    def heartbeat(self):
        return json.loads(self.root.with_name(self.root.name+".heartbeat.json").read_text())

    def test_full_diagnostic_waits_for_horizon(self):
        result=d.diagnostic(self.root,start=self.start)
        self.assertEqual(result["status"],"INCREMENTAL_MULTIBLOCK_DIAGNOSTIC_VERIFIED")
        self.assertEqual(result["sufficient_blocks"],4)
        self.assertEqual(self.heartbeat()["phase"],"FINISHED")
        self.assertFalse(self.heartbeat()["authorizes_collection"])
        self.assertFalse((self.root/"heartbeat.json").exists())
        self.assertEqual(self.supervisor.call_count,4)
        self.engine.finalize.assert_called_once()
        self.assertFalse(result["authorizes_collection"])
        self.assertFalse(result["authorizes_trades"])
        self.assertFalse(result["authorizes_learning"])
        self.assertFalse(result["coverage_certified"])
        self.assertTrue(result["evaluation_sealed"])
        self.assertEqual(json.loads((self.root/"diagnostic_report.json").read_text()),result)

    def test_real_refused_before_engine(self):
        self.config.MODO_CUENTA="REAL"
        with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
            d.diagnostic(self.root,start=self.start)
        self.factory.assert_not_called()
        self.supervisor.assert_not_called()

    def test_existing_root_refused(self):
        self.root.mkdir()
        with self.assertRaisesRegex(ValueError,"NEW_DIAGNOSTIC_ROOT_REQUIRED"):
            d.diagnostic(self.root,start=self.start)
        self.factory.assert_not_called()

    def test_missed_start_refused(self):
        self.clock=(self.start+21)*self.ns
        result=d.diagnostic(self.root,start=self.start)
        self.assertEqual(result["status"],"STOP_MISSED_DIAGNOSTIC_BLOCK")
        self.engine.step.assert_not_called()
        self.supervisor.assert_not_called()

    def test_insufficient_budget_never_calls_supervisor(self):
        self.budget_seconds=779
        with self.assertRaisesRegex(ValueError,"SUPERVISOR_REJECTED"):
            d.diagnostic(self.root,start=self.start)
        self.supervisor.assert_not_called()
        self.engine.finalize.assert_not_called()
        report=json.loads((self.root/"diagnostic_report.json").read_text())
        self.assertEqual(report["status"],"STOP_INCREMENTAL_EXCEPTION")

    def test_admission_delay_prevents_capture(self):
        self.delay=29
        with self.assertRaisesRegex(ValueError,"SUPERVISOR_REJECTED"):
            d.diagnostic(self.root,start=self.start)
        self.supervisor.assert_not_called()

    def test_interrupt_never_finalizes(self):
        self.supervisor.side_effect=KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            d.diagnostic(self.root,start=self.start)
        self.engine.finalize.assert_not_called()
        self.assertEqual(self.heartbeat()["phase"],"STOPPED")
        self.assertEqual(json.loads((self.root/"diagnostic_report.json").read_text())["status"],
                         "STOP_INCREMENTAL_EXCEPTION")

    def test_final_mismatch_not_certified(self):
        self.engine.finalize.side_effect=None
        self.engine.finalize.return_value={"status":"EXPERIMENTAL_FINAL_VERIFIED",
                                          "summary":{"verified_blocks":4,"records":39}}
        with self.assertRaisesRegex(ValueError,"DIAGNOSTIC_RECORD_COUNT"):
            d.diagnostic(self.root,start=self.start)
        self.assertEqual(json.loads((self.root/"diagnostic_report.json").read_text())["status"],
                         "DIAGNOSTIC_IN_PROGRESS")

    def test_capture_phase_persisted_during_supervisor(self):
        original=self.supervise
        def capture(*args,**kwargs):
            self.assertEqual(self.heartbeat()["phase"],"CAPTURE")
            self.assertEqual(self.heartbeat()["index"],self.index)
            return original(*args,**kwargs)
        self.supervisor.side_effect=capture
        d.diagnostic(self.root,start=self.start)
        self.assertEqual(self.heartbeat()["phase"],"FINISHED")

    def test_existing_heartbeat_refused(self):
        path=self.root.with_name(self.root.name+".heartbeat.json")
        path.write_text("previous run")
        with self.assertRaisesRegex(ValueError,"NEW_HEARTBEAT_REQUIRED"):
            d.diagnostic(self.root,start=self.start)
        self.supervisor.assert_not_called()
        self.assertEqual(path.read_text(),"previous run")

    def test_heartbeat_error_before_capture(self):
        original=d.Heartbeat.pulse
        def pulse(h,phase,*,index=None):
            if phase=="CAPTURE":
                raise OSError("heartbeat disk failure")
            return original(h,phase,index=index)
        with patch.object(d.Heartbeat,"pulse",pulse):
            with self.assertRaisesRegex(OSError,"heartbeat disk failure"):
                d.diagnostic(self.root,start=self.start)
        self.supervisor.assert_not_called()
        self.engine.finalize.assert_not_called()
        self.assertEqual(self.heartbeat()["phase"],"STOPPED")

if __name__=="__main__":
    unittest.main()
