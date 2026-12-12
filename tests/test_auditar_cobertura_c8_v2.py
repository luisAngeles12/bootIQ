import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from plan_c8_propuesto_v2 import propose
from coordinador_c8_offline_v2 import prepare, validate_proposal
from registro_captura_desarrollo_v2 import Journal
from auditar_cobertura_c8_v2 import audit_c8
from cobertura_desarrollo_v2 import summarize

class C8CoverageTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.start=1797206400
        self.proposal=propose(self.start,now=self.start-60)
        self.plan=validate_proposal(self.proposal)
        prepare(self.root,self.proposal,now_ns=(self.start-60)*10**9,
                lock_path=self.lock,usage=lambda p:SimpleNamespace(free=100*1024**3))
        self.path=self.root/"progress.json"
        self.now=self.plan.end*10**9

    def audit(self):
        return audit_c8(self.root,self.proposal,now_ns=self.now,
                        expected_progress_sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),
                        lock_path=self.lock)

    def terminal(self,complete=False):
        j=Journal(self.root,self.plan)
        blocks=[dict(index=i,bounds=list(self.plan.bounds(i)),state="MISSED",
                     reason="SYNTHETIC_TEST") for i in range(self.plan.count)]
        if complete:
            t=self.start*10**9
            self.e=dict(session="pilot_"+"a"*32,supervisor="supervisor_"+"b"*32,
                        first_receive_ns=t+1,last_receive_ns=t+2,records=2,
                        manifest_sha256="c"*64,stored_bytes=100)
            blocks[0].update(state="COMPLETE",evidence=self.e)
            self.session=self.root/"block_0000"/self.e["supervisor"]/"attempt_01"/self.e["session"]
            self.session.mkdir(parents=True)
        j._commit(blocks)

    def test_early_horizon(self):
        self.now-=1
        with self.assertRaisesRegex(ValueError,"C8_HORIZON_NOT_ELAPSED"):
            self.audit()

    def test_incomplete_journal(self):
        with self.assertRaisesRegex(ValueError,"C8_TERMINAL_JOURNAL_REQUIRED"):
            self.audit()

    def test_all_missed(self):
        self.terminal()
        raw=self.path.read_bytes()
        r=self.audit()
        self.assertEqual(r["missed_blocks"],1920)
        self.assertEqual(r["coverage"]["sufficient_blocks"],0)
        self.assertFalse(r["coverage"]["proposed_threshold_met"])
        self.assertFalse(r["authorizes_collection"])
        self.assertTrue(r["evaluation_sealed"])
        self.assertEqual(self.path.read_bytes(),raw)

    def test_untracked_missed_files(self):
        self.terminal()
        (self.root/"block_0000").mkdir()
        with self.assertRaisesRegex(ValueError,"UNTRACKED_BLOCK"):
            self.audit()

    def test_evidence_mismatch(self):
        self.terminal(complete=True)
        with patch("integrar_evidencia_desarrollo_v2.EvidenceRegistry._reconcile",
                   return_value=[(0,self.e)]), patch(
                   "auditar_cobertura_c8_v2.inspect_coverage",
                   return_value=dict(index=0,sufficient=True,evidence=dict(self.e,records=3))):
            with self.assertRaisesRegex(ValueError,"COVERAGE_EVIDENCE_MISMATCH"):
                self.audit()

    def test_valid_but_insufficient(self):
        self.terminal(complete=True)
        with patch("integrar_evidencia_desarrollo_v2.EvidenceRegistry._reconcile",
                   return_value=[(0,self.e)]), patch(
                   "auditar_cobertura_c8_v2.inspect_coverage",
                   return_value=dict(index=0,sufficient=True,evidence=self.e)):
            r=self.audit()
        self.assertEqual(r["coverage"]["sufficient_blocks"],1)
        self.assertFalse(r["coverage"]["proposed_threshold_met"])
        self.assertFalse(r["coverage_certified"])

    def test_threshold_exact(self):
        b=[dict(index=i,sufficient=True) for i in range(1536)]
        self.assertTrue(summarize(b,self.plan)["proposed_threshold_met"])
        self.assertFalse(summarize(b[:-1],self.plan)["proposed_threshold_met"])
        self.assertEqual(self.proposal["criteria"]["minimum_sufficient_days"],16)
        self.assertEqual(self.proposal["criteria"]["minimum_sufficient_blocks_per_day"],72)

if __name__=="__main__":
    unittest.main()
