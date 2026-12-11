import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import recuperar_diagnostico_multibloque_v2 as r
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from bloqueo_intravela_v2 import CaptureLock

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"diagnostic"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.now=self.plan.end*10**9
        j=Journal(self.root,self.plan)
        j.begin(0,self.plan.start*10**9)
        self.original=j.path.read_bytes()
        self.part=self.root/"block_0000"/"segment.jsonl.part"
        self.part.parent.mkdir()
        self.payload=b'{"receive_ns":1796860800000000000}\n'
        self.part.write_bytes(self.payload)
        p=patch.object(r,"DEFAULT_LOCK",self.lock)
        p.start()
        self.addCleanup(p.stop)

    def test_recovery_preserves_files_and_original_progress(self):
        result=r.recover(self.root,now_ns=self.now)
        self.assertEqual(result["status"],"INTERRUPTION_RECORDED")
        self.assertEqual(result["original_progress"],json.loads(self.original))
        self.assertEqual(result["original_progress_sha256"],hashlib.sha256(self.original).hexdigest())
        self.assertEqual(result["partial_files"],[dict(path="block_0000/segment.jsonl.part",bytes=len(self.payload),sha256=hashlib.sha256(self.payload).hexdigest())])
        self.assertEqual(self.part.read_bytes(),self.payload)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][0]["state"],"FAILED")
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][0]["reason"],"INTERRUPTED_UNVERIFIED")
        self.assertFalse(result["partial_certified"])
        self.assertFalse(result["authorizes_collection"])
        self.assertFalse(result["authorizes_trades"])
        self.assertFalse(result["authorizes_learning"])
        self.assertTrue(result["evaluation_sealed"])

    def test_unexpired_refused(self):
        with self.assertRaisesRegex(ValueError,"DIAGNOSTIC_NOT_EXPIRED"):
            r.recover(self.root,now_ns=self.now-1)
        self.assertEqual((self.root/"progress.json").read_bytes(),self.original)

    def test_active_pilot_refused(self):
        with CaptureLock(self.lock):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                r.recover(self.root,now_ns=self.now)
        self.assertEqual((self.root/"progress.json").read_bytes(),self.original)

    def test_active_supervisor_refused(self):
        with CaptureLock(self.lock.with_name(".intravela_v2.supervisor.lock")):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                r.recover(self.root,now_ns=self.now)
        self.assertEqual((self.root/"progress.json").read_bytes(),self.original)

    def test_prior_evidence_mismatch_refused(self):
        with patch.object(r.EvidenceRegistry,"_reconcile",side_effect=ValueError("PERSISTED_EVIDENCE_MISMATCH")):
            with self.assertRaisesRegex(ValueError,"PERSISTED_EVIDENCE_MISMATCH"):
                r.recover(self.root,now_ns=self.now)
        self.assertEqual((self.root/"progress.json").read_bytes(),self.original)
        self.assertFalse((self.root/"interruption_recovery.json").exists())

    def test_interrupted_recovery_keeps_prepared_report(self):
        with patch.object(r.Journal,"recover",side_effect=RuntimeError("INTERRUPTED")):
            with self.assertRaisesRegex(RuntimeError,"INTERRUPTED"):
                r.recover(self.root,now_ns=self.now)
        saved=json.loads((self.root/"interruption_recovery.json").read_text())
        self.assertEqual(saved["status"],"RECOVERY_PREPARED")
        with self.assertRaisesRegex(ValueError,"RECOVERY_REPORT_EXISTS"):
            r.recover(self.root,now_ns=self.now)
        self.assertEqual((self.root/"progress.json").read_bytes(),self.original)

if __name__=="__main__":
    unittest.main()
