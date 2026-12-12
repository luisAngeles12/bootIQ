import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from plan_c8_propuesto_v2 import propose
from coordinador_c8_offline_v2 import prepare, C8OfflineCoordinator, validate_proposal

class C8Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.start=1797206400
        self.now=self.start-60
        self.proposal=propose(self.start,now=self.now)

    def test_fixed_horizon(self):
        p=validate_proposal(self.proposal)
        self.assertEqual(p.count,1920)
        self.assertEqual(p.max_attempts,1)
        self.assertFalse(self.proposal["authorizes_collection"])

    def test_tampered_proposal(self):
        self.proposal["criteria"]["minimum_sufficient_days"]=1
        with self.assertRaisesRegex(ValueError,"PROPOSAL_MISMATCH"):
            validate_proposal(self.proposal)

    def test_late_prepare(self):
        with self.assertRaisesRegex(ValueError,"HORIZON_ALREADY_STARTED"):
            prepare(self.root,self.proposal,now_ns=self.start*10**9,lock_path=self.lock)
        self.assertFalse(self.root.exists())

    def test_prepare_and_block_capture(self):
        digest=prepare(self.root,self.proposal,now_ns=self.now*10**9,lock_path=self.lock)
        raw=(self.root/"progress.json").read_bytes()
        with C8OfflineCoordinator(self.root,self.proposal,now=lambda:self.now*10**9,
                                  expected_progress_sha256=digest,lock_path=self.lock) as engine:
            self.assertEqual(engine.target,0)
            with self.assertRaisesRegex(RuntimeError,"C8_CAPTURE_NOT_AUTHORIZED"):
                engine.step()
        self.assertEqual((self.root/"progress.json").read_bytes(),raw)
        with self.assertRaisesRegex(ValueError,"NEW_OFFLINE_ROOT_REQUIRED"):
            prepare(self.root,self.proposal,now_ns=self.now*10**9,lock_path=self.lock)

    def test_bad_digest(self):
        prepare(self.root,self.proposal,now_ns=self.now*10**9,lock_path=self.lock)
        raw=(self.root/"progress.json").read_bytes()
        with self.assertRaisesRegex(ValueError,"PROGRESS_DIGEST_MISMATCH"):
            with C8OfflineCoordinator(self.root,self.proposal,now=lambda:self.now*10**9,
                                      expected_progress_sha256="0"*64,lock_path=self.lock):
                pass
        self.assertEqual((self.root/"progress.json").read_bytes(),raw)

if __name__=="__main__":
    unittest.main()
