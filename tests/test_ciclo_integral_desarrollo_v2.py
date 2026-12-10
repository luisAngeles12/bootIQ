import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch, Mock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from ciclo_integral_desarrollo_v2 import cycle
from coordinador_captura_desarrollo_v2 import Coordinator
from bloqueo_intravela_v2 import CaptureLock

class Tests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)/"dataset"
        self.plan=Plan()
        self.ns=self.plan.start*10**9
        self.usage=lambda p:SimpleNamespace(free=20*1024**3)

    def run_cycle(self, supervisor, now=None, usage=None):
        return cycle(self.root,self.plan,now=now or (lambda:self.ns),
                     usage=usage or self.usage,synthetic_supervisor=supervisor)

    def state(self):
        return Journal(self.root,self.plan).data["blocks"][-1]["state"]

    def test_rejected_stops_reentry(self):
        supervisor=Mock(return_value={"status":"STOP_UNVERIFIED"})
        self.assertEqual(self.run_cycle(supervisor)["status"],"SYNTHETIC_REJECTED")
        self.assertEqual(self.state(),"FAILED")
        self.assertEqual(self.run_cycle(supervisor)["status"],"STOP_UNRESOLVED_OR_FAILED")
        supervisor.assert_called_once()

    def test_missing_evidence(self):
        with self.assertRaisesRegex(ValueError,"SUPERVISOR_COUNT"):
            self.run_cycle(lambda *a:{"status":"ACCEPTED"})
        self.assertEqual(self.state(),"FAILED")

    def test_exception(self):
        with self.assertRaises(OSError):
            self.run_cycle(Mock(side_effect=OSError("disk")))
        self.assertEqual(self.state(),"FAILED")

    def test_insufficient_time(self):
        supervisor=Mock()
        r=self.run_cycle(supervisor,now=lambda:self.ns+850*10**9)
        self.assertEqual(r["status"],"INSUFFICIENT_TIME")
        supervisor.assert_not_called()

    def test_before_horizon(self):
        supervisor=Mock()
        self.assertEqual(self.run_cycle(supervisor,now=lambda:self.ns-1)["status"],"BEFORE")
        supervisor.assert_not_called()

    def test_insufficient_disk(self):
        supervisor=Mock()
        with self.assertRaises((ValueError,RuntimeError)):
            self.run_cycle(supervisor,usage=lambda p:SimpleNamespace(free=0))
        supervisor.assert_not_called()

    def test_success_registry_handoff(self):
        def supervisor(block,budget):
            self.assertEqual(self.state(),"RUNNING")
            (block/("supervisor_"+"a"*32)).mkdir(parents=True)
            return {"status":"ACCEPTED"}
        evidence=dict(session="pilot_"+"b"*32,first_receive_ns=self.ns+1,
            last_receive_ns=self.ns+2,records=2,manifest_sha256="a"*64,
            stored_bytes=100)
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=evidence)):
            r=self.run_cycle(supervisor,now=lambda:self.ns+10)
        self.assertEqual(r["status"],"SYNTHETIC_RECORDED")
        self.assertEqual(self.state(),"COMPLETE")
        self.assertFalse(r["authorizes_collection"])
        self.assertFalse(r["authorizes_trades"])
        self.assertTrue(r["evaluation_sealed"])

    def test_interrupted_journal_blocks(self):
        Journal(self.root,self.plan).begin(0,self.ns)
        supervisor=Mock()
        self.assertEqual(self.run_cycle(supervisor)["status"],"STOP_UNRESOLVED_OR_FAILED")
        supervisor.assert_not_called()

    def test_lock_held_through_supervisor(self):
        def supervisor(block,budget):
            contender=Mock()
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                self.run_cycle(contender)
            contender.assert_not_called()
            return {"status":"STOP_UNVERIFIED"}
        self.assertEqual(self.run_cycle(supervisor)["status"],"SYNTHETIC_REJECTED")

    def test_clock_crosses_block_after_admission(self):
        supervisor=Mock()
        times=iter([self.ns,self.ns+900*10**9])
        result=self.run_cycle(supervisor,now=lambda:next(times))
        self.assertEqual(result["status"],"OUTSIDE_BLOCK")
        supervisor.assert_not_called()
        self.assertEqual(Journal(self.root,self.plan).data["blocks"],[])

    def test_clock_leaves_insufficient_budget_after_admission(self):
        supervisor=Mock()
        times=iter([self.ns,self.ns+850*10**9])
        result=self.run_cycle(supervisor,now=lambda:next(times))
        self.assertEqual(result["status"],"INSUFFICIENT_TIME")
        supervisor.assert_not_called()
        self.assertEqual(Journal(self.root,self.plan).data["blocks"],[])

    def test_untracked_block_refuses_launch(self):
        Journal(self.root,self.plan)
        (self.root/"block_0000").mkdir()
        supervisor=Mock()
        with self.assertRaisesRegex(ValueError,"UNTRACKED_BLOCK"):
            self.run_cycle(supervisor)
        supervisor.assert_not_called()

if __name__=="__main__":
    unittest.main()
