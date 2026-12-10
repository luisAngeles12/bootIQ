import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from auditar_cobertura_registro_v2 import audit_registry

class Tests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)/"dataset"
        self.plan=Plan()
        self.ns=self.plan.start*10**9
        self.supervisor="supervisor_"+"a"*32
        self.session="pilot_"+"b"*32
        self.evidence=dict(session=self.session,first_receive_ns=self.ns+1,
            last_receive_ns=self.ns+2,records=2,manifest_sha256="a"*64,
            stored_bytes=100)

    def recorded(self):
        Journal(self.root,self.plan).begin(0,self.ns)
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=self.evidence)):
            EvidenceRegistry(self.root,self.plan).record(0,self.supervisor,self.ns+10)
        self.base=self.root/"block_0000"/self.supervisor
        (self.base/"attempt_01"/self.session).mkdir(parents=True)

    def test_missing_blocks(self):
        Journal(self.root,self.plan)
        r=audit_registry(self.root,self.plan,self.ns)
        self.assertEqual(r["summary"]["missing_blocks"],1920)
        self.assertFalse(r["summary"]["proposed_threshold_met"])
        self.assertFalse(r["authorizes_collection"])
        self.assertTrue(r["evaluation_sealed"])

    def test_recorded_insufficient(self):
        self.recorded()
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=self.evidence)), patch(
                   "auditar_cobertura_registro_v2.inspect_coverage",
                   return_value=dict(index=0,sufficient=False,evidence=self.evidence)):
            r=audit_registry(self.root,self.plan,self.ns+20)
        self.assertEqual(r["summary"]["observed_blocks"],1)
        self.assertEqual(r["summary"]["sufficient_blocks"],0)
        self.assertEqual(r["summary"]["missing_blocks"],1919)

    def test_changed_coverage_evidence(self):
        self.recorded()
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=self.evidence)), patch(
                   "auditar_cobertura_registro_v2.inspect_coverage",
                   return_value=dict(index=0,sufficient=True,evidence=dict(self.evidence,records=3))):
            with self.assertRaisesRegex(ValueError,"COVERAGE_EVIDENCE_MISMATCH"):
                audit_registry(self.root,self.plan,self.ns+20)

    def test_duplicate_session_path(self):
        self.recorded()
        (self.base/"attempt_02"/self.session).mkdir(parents=True)
        with patch("integrar_evidencia_desarrollo_v2.reconcile_supervisor",
                   return_value=dict(evidence=self.evidence)):
            with self.assertRaisesRegex(ValueError,"COVERAGE_SESSION_COUNT"):
                audit_registry(self.root,self.plan,self.ns+20)

    def test_disk_limit(self):
        Journal(self.root,self.plan)
        with patch("auditar_cobertura_registro_v2.inventory",
                   return_value=dict(stored_bytes=self.plan.max_total_bytes+1)):
            with self.assertRaisesRegex(ValueError,"TOTAL_DISK_BUDGET"):
                audit_registry(self.root,self.plan,self.ns)

if __name__=="__main__":
    unittest.main()
