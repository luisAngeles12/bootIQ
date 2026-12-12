import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from bloqueo_intravela_v2 import CaptureLock
import ciclo_reanudable_pasivo_v2 as passive

class PassiveResumeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.j.begin(0,self.at(0))
        self.j.fail(0,"INTERRUPTED_UNVERIFIED")
        self.now=self.at(1)
        self.config=SimpleNamespace(MODO_CUENTA="PRACTICE")
        for p in (patch.dict(sys.modules,{"config":self.config}),
                  patch.object(passive.time,"time_ns",lambda:self.now),
                  patch.object(passive.shutil,"disk_usage",lambda root:SimpleNamespace(free=100*1024**3))):
            p.start()
            self.addCleanup(p.stop)

    def at(self,i):
        return (self.plan.start+900*i+2)*10**9

    def cycle(self):
        engine=passive.PassiveResumeCycle(self.root,self.plan)
        engine.lock_path=self.lock
        return engine

    def supervisor(self,path,seconds,**kwargs):
        self.assertEqual(seconds,780)
        self.assertEqual(kwargs["attempts"],1)
        self.assertEqual(kwargs["resume_index"],2)
        self.assertGreaterEqual(kwargs["total_timeout"],780)
        self.assertEqual(kwargs["resume_sha256"],hashlib.sha256(self.j.path.read_bytes()).hexdigest())
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"RUNNING")
        with CaptureLock(self.lock):
            for lock in (self.lock.with_name(".intravela_v2.supervisor.lock"),
                         self.root.with_name(self.root.name+".coordinator.lock")):
                with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                    with CaptureLock(lock):
                        pass
            p=path/"supervisor_00000000000000000000000000000002"
            p.mkdir()
            (p/"synthetic").write_bytes(b"offline")
        return dict(status="ACCEPTED")

    def evidence(self,i,s,t):
        return dict(first_receive_ns=self.at(i),last_receive_ns=self.at(i),records=10,
                    manifest_sha256=f"{i+1:064x}",session=f"pilot_{i:032x}",
                    supervisor=s,stored_bytes=100)

    def test_passive_supervisor_handoff(self):
        with patch.object(passive,"supervise",side_effect=self.supervisor) as launch, patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=lambda reg,i,s,t:self.evidence(i,s,t)):
            with self.cycle() as engine:
                self.now=self.at(2)
                engine.record_elapsed_missed()
                result=engine.step()
                self.assertIsNotNone(engine.pilot_stack)
            self.assertEqual(launch.call_count,1)
        self.assertEqual(result["status"],"PASSIVE_RESUME_DIAGNOSTIC_RECORDED")
        self.assertFalse(result["authorizes_trades"])
        self.assertFalse(result["authorizes_learning"])
        self.assertTrue(result["evaluation_sealed"])

    def test_real_rejected_before_context(self):
        self.config.MODO_CUENTA="REAL"
        with patch.object(passive,"supervise") as launch:
            with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
                with self.cycle():
                    pass
            launch.assert_not_called()

    def test_mode_changed_before_producer(self):
        with patch.object(passive,"supervise") as launch:
            with self.cycle() as engine:
                self.now=self.at(2)
                engine.record_elapsed_missed()
                self.config.MODO_CUENTA="REAL"
                with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
                    engine.step()
            launch.assert_not_called()

    def test_timeout_rejection_preserves_history(self):
        with patch.object(passive,"supervise",return_value=dict(status="STOP_TIMEOUT")):
            with self.cycle() as engine:
                self.now=self.at(2)
                engine.record_elapsed_missed()
                with self.assertRaisesRegex(ValueError,"SUPERVISOR_REJECTED"):
                    engine.step()
        self.assertEqual([b["state"] for b in Journal(self.root,self.plan).data["blocks"]],
                         ["FAILED","MISSED","FAILED"])

if __name__=="__main__":
    unittest.main()
