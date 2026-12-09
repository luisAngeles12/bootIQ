import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry

class Tests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)/"dataset"
        self.plan = Plan()
        self.ns = self.plan.start*10**9
        self.registry = EvidenceRegistry(self.root,self.plan)
        self.supervisor = "supervisor_"+"a"*32
        self.evidence = dict(session="pilot_"+"b"*32,
                             first_receive_ns=self.ns+1,last_receive_ns=self.ns+2,
                             records=2,manifest_sha256="a"*64,
                             stored_bytes=100)
        self.journal().begin(0,self.ns)

    def journal(self):
        return Journal(self.root,self.plan)

    def record(self):
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=self.evidence)):
            return self.registry.record(0,self.supervisor,self.ns+10)

    def test_record_and_reopen(self):
        self.assertEqual(self.record()["status"],"OFFLINE_RECORDED")
        self.assertEqual(self.journal().data["blocks"][0]["state"],"COMPLETE")
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=self.evidence)):
            self.assertEqual(self.registry.verify_registry(self.ns+20)["verified_blocks"],1)

    def test_duplicate_record(self):
        self.record()
        with self.assertRaisesRegex(RuntimeError,"NO_RUNNING_BLOCK"):
            self.record()

    def test_invalid_supervisor(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SUPERVISOR_ID"):
            self.registry.record(0,"../outside",self.ns+10)

    def test_changed_evidence(self):
        self.record()
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=dict(self.evidence,records=3))):
            with self.assertRaisesRegex(ValueError,"PERSISTED_EVIDENCE_MISMATCH"):
                self.registry.verify_registry(self.ns+20)

    def test_disk_refusal(self):
        with patch("integrar_evidencia_desarrollo_v2.inventory",
                   return_value=dict(stored_bytes=self.plan.max_total_bytes+1)):
            with self.assertRaisesRegex(ValueError,"TOTAL_DISK_BUDGET"):
                self.record()
        self.assertEqual(self.journal().data["blocks"][0]["state"],"RUNNING")

    def test_verification_failure(self):
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   side_effect=ValueError("CORRUPT")):
            with self.assertRaisesRegex(ValueError,"CORRUPT"):
                self.registry.record(0,self.supervisor,self.ns+10)
        self.assertEqual(self.journal().data["blocks"][0]["state"],"RUNNING")

    def test_write_failure(self):
        with patch("registro_captura_desarrollo_v2.atomic_json",side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.record()
        self.assertEqual(self.journal().data["blocks"][0]["state"],"RUNNING")

if __name__=="__main__":
    unittest.main()
