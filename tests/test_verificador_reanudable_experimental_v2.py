import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from registro_captura_desarrollo_v2 import Journal
from plan_captura_desarrollo_v2 import Plan
from verificador_reanudable_experimental_v2 import ResumableVerifier

class ResumableTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.reg=Mock()
        self.reg.root=self.root.resolve()
        self.reg.plan=self.plan
        self.reg._reconcile.side_effect=lambda j,t:[(b["index"],b["evidence"]) for b in j.data["blocks"] if b["state"]=="COMPLETE"]
        self.reg._verified.side_effect=lambda i,s,t:self.j.data["blocks"][i]["evidence"]

    def at(self,i):
        return (self.plan.start+900*i+2)*10**9

    def append(self,state):
        i=len(self.j.data["blocks"])
        b=dict(index=i,bounds=list(self.plan.bounds(i)),state=state,reason="TEST")
        if state=="COMPLETE":
            b["evidence"]=dict(first_receive_ns=self.at(i),last_receive_ns=self.at(i),records=10,
                               manifest_sha256=f"{i+1:064x}",session=f"pilot_{i:032x}",
                               supervisor=f"supervisor_{i:032x}",stored_bytes=100)
        if state in ("COMPLETE","FAILED"):
            p=self.root/f"block_{i:04d}"
            p.mkdir()
            (p/"sample").write_bytes(b"original")
        self.j._commit(self.j.data["blocks"]+[b])

    def verifier(self,window=1):
        return ResumableVerifier(self.reg,self.j,self.at(4),window=window)

    def test_sparse_restart_and_final(self):
        self.append("COMPLETE")
        self.append("FAILED")
        v=self.verifier()
        self.append("MISSED")
        v.advance(self.j,self.at(3))
        self.append("COMPLETE")
        r=v.advance(self.j,self.at(4))
        self.assertEqual((r["complete_blocks"],r["failed_blocks"],r["missed_blocks"]),(2,1,1))
        v=self.verifier()
        r=v.finalize(self.j,self.at(4))
        self.assertEqual(r["status"],"OFFLINE_SPARSE_FINAL_VERIFIED")
        self.assertEqual(r["summary"]["records"],20)
        self.assertFalse(r["authorizes_collection"])
        self.assertFalse(r["coverage_certified"])
        self.assertTrue(r["evaluation_sealed"])

    def test_old_mutation_detected_at_final(self):
        for state in ("COMPLETE","FAILED","MISSED","COMPLETE"):
            self.append(state)
        v=self.verifier()
        (self.root/"block_0000"/"sample").write_bytes(b"modified")
        with self.assertRaises(ValueError):
            v.finalize(self.j,self.at(4))
        self.assertTrue(v.closed)

    def test_recent_mutation_detected_at_advance(self):
        self.append("FAILED")
        v=self.verifier()
        (self.root/"block_0000"/"sample").write_bytes(b"modified")
        self.append("MISSED")
        with self.assertRaises(ValueError):
            v.advance(self.j,self.at(2))

    def test_missed_files_refused(self):
        self.append("MISSED")
        (self.root/"block_0000").mkdir()
        with self.assertRaisesRegex(ValueError,"MISSED_BLOCK_HAS_FILES"):
            self.verifier()

    def test_running_refused(self):
        self.j.begin(0,self.at(0))
        with self.assertRaisesRegex(ValueError,"UNRESOLVED_RUNNING_BLOCK"):
            self.verifier()

    def test_prefix_mutation_refused(self):
        self.append("FAILED")
        v=self.verifier()
        self.j._commit([dict(self.j.data["blocks"][0],reason="changed")])
        self.append("MISSED")
        with self.assertRaisesRegex(ValueError,"JOURNAL_PREFIX_MISMATCH"):
            v.advance(self.j,self.at(2))

    def test_premature_final_refused(self):
        self.append("COMPLETE")
        v=self.verifier()
        with self.assertRaisesRegex(ValueError,"COMPLETE_EXPIRED_HORIZON_REQUIRED"):
            v.finalize(self.j,self.at(4))

    def test_future_missed_refused(self):
        v=ResumableVerifier(self.reg,self.j,self.at(0))
        self.append("MISSED")
        with self.assertRaisesRegex(ValueError,"BLOCK_NOT_ELAPSED"):
            v.advance(self.j,self.at(0))

    def test_untracked_directory_refused(self):
        (self.root/"block_0003").mkdir()
        with self.assertRaisesRegex(ValueError,"UNTRACKED_BLOCK"):
            self.verifier()

    def test_final_reconciliation_mismatch(self):
        for state in ("COMPLETE","FAILED","MISSED","COMPLETE"):
            self.append(state)
        v=self.verifier()
        self.reg._reconcile.side_effect=None
        self.reg._reconcile.return_value=[]
        with self.assertRaisesRegex(ValueError,"FINAL_RECEIPT_MISMATCH"):
            v.finalize(self.j,self.at(4))

if __name__=="__main__":
    unittest.main()
