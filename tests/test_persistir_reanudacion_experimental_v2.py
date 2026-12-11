import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from benchmark_reconciliacion_v2 import snapshot
import persistir_reanudacion_experimental_v2 as p

class PersistenceTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        patcher=patch.object(p,"DEFAULT_LOCK",self.lock)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.plan=Plan(start=1796860800,end=1796868000,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.j.begin(0,(self.plan.start+2)*10**9)
        partial=self.root/"block_0000"/"segment.jsonl.part"
        partial.parent.mkdir()
        partial.write_bytes(b'{"partial":true}\n')
        self.now=(self.plan.start+2702)*10**9

    def digest(self):
        return hashlib.sha256(self.j.path.read_bytes()).hexdigest()

    def persist(self,digest=None):
        return p.persist(self.root,now_ns=self.now,
                         expected_progress_sha256=digest if digest is not None else self.digest())

    def test_persist_and_preserve_partial(self):
        before=snapshot(self.root)
        old=self.digest()
        result=self.persist()
        reread=Journal(self.root,self.plan)
        self.assertEqual([b["state"] for b in reread.data["blocks"]],
                         ["FAILED","MISSED","MISSED"])
        self.assertEqual(result["status"],"OFFLINE_RESTART_TRANSITIONS_PERSISTED")
        self.assertEqual(result["original_progress_sha256"],old)
        self.assertEqual(result["progress_sha256"],self.digest())
        self.assertEqual(result["next_future_index"],4)
        self.assertTrue(result["evidence_unchanged"])
        self.assertEqual({k:v for k,v in before.items() if k!="progress.json"},
                         {k:v for k,v in snapshot(self.root).items() if k!="progress.json"})
        for key in ("authorizes_collection","authorizes_recovery","authorizes_trades",
                    "authorizes_learning","coverage_certified"):
            self.assertIs(result[key],False)
        self.assertIs(result["evaluation_sealed"],True)

    def test_stale_digest_refused(self):
        before=snapshot(self.root)
        with self.assertRaisesRegex(ValueError,"PROGRESS_DIGEST_MISMATCH"):
            self.persist("0"*64)
        self.assertEqual(before,snapshot(self.root))

    def test_repeated_recovery_no_duplicate_transitions(self):
        self.persist()
        before=snapshot(self.root)
        result=self.persist()
        self.assertEqual(result["transitions"],[])
        self.assertEqual(before,snapshot(self.root))

    def test_interruption_before_commit(self):
        before=snapshot(self.root)
        with patch.object(Journal,"_commit",side_effect=KeyboardInterrupt()):
            with self.assertRaises(KeyboardInterrupt):
                self.persist()
        self.assertEqual(before,snapshot(self.root))
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][0]["state"],"RUNNING")

    def test_interruption_after_commit(self):
        original=Journal._commit
        old=self.digest()
        def interrupted(journal,blocks):
            original(journal,blocks)
            raise KeyboardInterrupt()
        with patch.object(Journal,"_commit",interrupted):
            with self.assertRaises(KeyboardInterrupt):
                self.persist()
        self.assertNotEqual(old,self.digest())
        with self.assertRaisesRegex(ValueError,"PROGRESS_DIGEST_MISMATCH"):
            self.persist(old)
        result=self.persist()
        self.assertEqual(result["transitions"],[])
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][0]["state"],"FAILED")

    def test_unresolved_temp_refused(self):
        self.j.path.with_suffix(".tmp").write_bytes(b"incomplete")
        before=snapshot(self.root)
        with self.assertRaisesRegex(RuntimeError,"UNRESOLVED_JOURNAL_TEMP"):
            self.persist()
        self.assertEqual(before,snapshot(self.root))

    def test_active_lock_refused(self):
        before=snapshot(self.root)
        with CaptureLock(self.lock):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                self.persist()
        self.assertEqual(before,snapshot(self.root))

    def test_expired_horizon_no_future(self):
        self.now=self.plan.end*10**9
        result=self.persist()
        self.assertIsNone(result["next_future_index"])
        blocks=Journal(self.root,self.plan).data["blocks"]
        self.assertEqual(len(blocks),self.plan.count)
        self.assertEqual(blocks[0]["state"],"FAILED")
        self.assertTrue(all(b["state"]=="MISSED" for b in blocks[1:]))

if __name__=="__main__":
    unittest.main()
