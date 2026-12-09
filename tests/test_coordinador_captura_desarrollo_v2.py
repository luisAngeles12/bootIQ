import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from coordinador_captura_desarrollo_v2 import Coordinator

class Tests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name) / "dataset"
        base = Plan()
        self.plan = replace(base, end=base.start+2700)
        self.ns = self.plan.start*10**9
        self.c = Coordinator(self.root, self.plan)
        self.usage = lambda p: SimpleNamespace(free=20*1024**3)

    def step(self, seconds):
        return self.c.step(self.ns+seconds*10**9, usage=self.usage)

    def journal(self):
        return Journal(self.root, self.plan)

    def test_before(self):
        self.assertEqual(self.step(-1)["status"], "BEFORE")
        self.assertEqual(self.journal().data["blocks"], [])

    def test_admission_does_not_capture(self):
        r = self.step(0)
        self.assertEqual(r["status"], "OFFLINE_ADMISSION_ONLY")
        self.assertEqual(r["index"], 0)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        self.assertEqual(self.journal().data["blocks"], [])

    def test_elapsed_and_restart(self):
        self.assertEqual(self.step(1800)["index"], 2)
        self.c = Coordinator(self.root, self.plan)
        self.assertEqual(self.step(1801)["index"], 2)
        self.assertEqual([b["state"] for b in self.journal().data["blocks"]],
                         ["MISSED", "MISSED"])

    def test_horizon_ended(self):
        self.assertEqual(self.step(2700)["status"], "HORIZON_ENDED")
        self.assertEqual(self.step(2800)["status"], "HORIZON_ENDED")
        self.assertEqual(len(self.journal().data["blocks"]), 3)

    def test_running_stops(self):
        self.step(0)
        self.journal().begin(0, self.ns)
        self.assertEqual(self.step(900)["status"], "STOP_UNRESOLVED_OR_FAILED")

    def test_failed_stops(self):
        self.step(0)
        j = self.journal()
        j.begin(0, self.ns)
        j.fail(0, "TEST_FAILURE")
        self.assertEqual(self.step(900)["status"], "STOP_UNRESOLVED_OR_FAILED")

    def test_disk_refusal(self):
        with self.assertRaisesRegex(RuntimeError, "FREE_DISK_RESERVE"):
            self.c.step(self.ns, usage=lambda p: SimpleNamespace(free=0))
        self.assertEqual(self.journal().data["blocks"], [])

    def test_persisted_evidence_reconciled(self):
        self.step(0)
        j = self.journal()
        j.begin(0, self.ns)
        evidence = dict(session="pilot_test", first_receive_ns=self.ns,
                        last_receive_ns=self.ns+1, records=2,
                        manifest_sha256="a"*64, stored_bytes=100)
        j.complete(0, evidence)
        with patch("coordinador_captura_desarrollo_v2.inspect_session", return_value=evidence):
            r = self.step(900)
            self.assertEqual(r["summary"]["verified_blocks"], 1)
        with patch("coordinador_captura_desarrollo_v2.inspect_session",
                   return_value=dict(evidence, records=3)):
            with self.assertRaisesRegex(ValueError, "PERSISTED_EVIDENCE_MISMATCH"):
                self.step(900)

    def test_lock_refusal(self):
        from bloqueo_intravela_v2 import CaptureLock
        with CaptureLock(self.c.lock):
            with self.assertRaises(RuntimeError):
                self.step(0)


    def test_nested_registry_reconciled_after_restart(self):
        from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
        self.step(0)
        self.journal().begin(0, self.ns)
        evidence = dict(session="pilot_"+"b"*32, first_receive_ns=self.ns,
                        last_receive_ns=self.ns+1, records=2,
                        manifest_sha256="a"*64, stored_bytes=100)
        supervisor = "supervisor_"+"c"*32
        registry = EvidenceRegistry(self.root,self.plan)
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=evidence)) as verify:
            registry.record(0,supervisor,self.ns+10)
            self.c = Coordinator(self.root,self.plan)
            self.assertEqual(self.step(900)["summary"]["verified_blocks"],1)
            self.assertEqual(verify.call_args.args[0].resolve(),
                             (self.root/"block_0000"/supervisor).resolve())
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=dict(evidence,records=3))):
            with self.assertRaisesRegex(ValueError,"PERSISTED_EVIDENCE_MISMATCH"):
                self.step(900)

    def test_invalid_direct_session_path(self):
        self.step(0)
        j = self.journal()
        j.begin(0,self.ns)
        j.complete(0,dict(session="../outside",first_receive_ns=self.ns,
                          last_receive_ns=self.ns+1,records=2,
                          manifest_sha256="a"*64,stored_bytes=100))
        with self.assertRaisesRegex(ValueError,"INVALID_SESSION"):
            self.step(900)

if __name__ == "__main__":
    unittest.main()
