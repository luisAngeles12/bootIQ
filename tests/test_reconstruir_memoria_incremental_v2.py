import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from benchmark_reconciliacion_v2 import snapshot
import reconstruir_memoria_incremental_v2 as m

class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        p=patch.object(m,"DEFAULT_LOCK",self.lock)
        p.start()
        self.addCleanup(p.stop)
        self.plan=Plan(start=1796860800,end=1796868000,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.now=self.plan.end*10**9

    def reconstruct(self,window=4):
        before=snapshot(self.root)
        result=m.reconstruct(self.root,now_ns=self.now,window=window)
        self.assertEqual(snapshot(self.root),before)
        for key in ("authorizes_collection","authorizes_recovery","authorizes_trades",
                    "authorizes_learning","coverage_certified"):
            self.assertIs(result[key],False)
        self.assertIs(result["evaluation_sealed"],True)
        return result

    def sparse(self):
        blocks=[]
        receipts=[]
        for i,state in enumerate(("COMPLETE","FAILED","MISSED","COMPLETE","FAILED")):
            block=dict(index=i,bounds=list(self.plan.bounds(i)),state=state,reason="TEST")
            if state=="COMPLETE":
                now=(self.plan.bounds(i)[0]+2)*10**9
                evidence=dict(first_receive_ns=now,last_receive_ns=now,records=10,
                              manifest_sha256=f"{i+1:064x}",session=f"pilot_{i:032x}",stored_bytes=100,
                              supervisor=f"supervisor_{i:032x}")
                block["evidence"]=evidence
                receipts.append((i,evidence))
            if i in (0,1,3):
                path=self.root/f"block_{i:04d}"
                path.mkdir()
                (path/"evidence.bin").write_bytes(bytes([i]))
            blocks.append(block)
        self.j._commit(blocks)
        return receipts

    def test_sparse_checkpoint(self):
        receipts=self.sparse()
        with patch.object(m.EvidenceRegistry,"_verified",side_effect=[e for _,e in receipts]) as verify:
            r=self.reconstruct(window=2)
        self.assertEqual(verify.call_count,2)
        self.assertEqual(r["receipts"],receipts)
        self.assertEqual((r["complete_blocks"],r["failed_blocks"],r["missed_blocks"]),(2,2,1))
        self.assertEqual(r["recent_indices"],[3,4])
        self.assertEqual(set(r["block_snapshots"]),{0,1,3,4})
        self.assertIsNone(r["block_snapshots"][4])
        self.assertEqual(r["next_unrecorded_index"],5)
        self.assertEqual(r["summary"]["records"],20)
        self.assertEqual(r["progress_sha256"],hashlib.sha256(self.j.path.read_bytes()).hexdigest())

    def test_empty(self):
        r=self.reconstruct()
        self.assertEqual(r["receipts"],[])
        self.assertEqual(r["next_unrecorded_index"],0)

    def test_running_refused(self):
        self.j.begin(0,(self.plan.start+2)*10**9)
        with self.assertRaisesRegex(ValueError,"UNRESOLVED_RUNNING_BLOCK"):
            self.reconstruct()

    def test_untracked_block_refused(self):
        (self.root/"block_0000").mkdir()
        with self.assertRaisesRegex(ValueError,"UNTRACKED_BLOCK"):
            self.reconstruct()

    def test_missed_block_files_refused(self):
        self.j.miss(0,self.now)
        (self.root/"block_0000").mkdir()
        with self.assertRaisesRegex(ValueError,"UNTRACKED_BLOCK"):
            self.reconstruct()

    def test_evidence_mismatch(self):
        receipts=self.sparse()
        changed=dict(receipts[0][1],records=11)
        with patch.object(m.EvidenceRegistry,"_verified",return_value=changed):
            with self.assertRaisesRegex(ValueError,"PERSISTED_EVIDENCE_MISMATCH"):
                self.reconstruct()

    def test_missing_complete_directory(self):
        receipts=self.sparse()
        path=self.root/"block_0000"
        (path/"evidence.bin").unlink()
        path.rmdir()
        with patch.object(m.EvidenceRegistry,"_verified",side_effect=[e for _,e in receipts]):
            with self.assertRaisesRegex(ValueError,"MISSING_COMPLETE_BLOCK"):
                self.reconstruct()

    def test_active_lock_refused(self):
        with CaptureLock(self.lock):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                self.reconstruct()

    def test_invalid_window(self):
        for value in (0,17,True,1.5):
            with self.assertRaisesRegex(ValueError,"INVALID_WINDOW"):
                self.reconstruct(window=value)

    def test_missing_journal(self):
        self.j.path.unlink()
        with self.assertRaisesRegex(ValueError,"EXISTING_JOURNAL_REQUIRED"):
            self.reconstruct()
        self.assertFalse(self.j.path.exists())

if __name__=="__main__":
    unittest.main()
