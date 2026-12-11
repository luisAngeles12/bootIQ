import hashlib
import tempfile
import unittest
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from validar_admision_piloto_reanudable_v2 import validate_admission

class AdmissionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.now=(self.plan.start+2)*10**9
        self.j.begin(0,self.now)
        self.digest=self.hash()

    def hash(self):
        return hashlib.sha256(self.j.path.read_bytes()).hexdigest()

    def check(self,**kwargs):
        args=dict(index=0,expected_progress_sha256=self.digest,now_ns=self.now)
        args.update(kwargs)
        with CaptureLock(self.lock):
            return validate_admission(self.root,**args)

    def test_valid(self):
        before=self.j.path.read_bytes()
        r=self.check()
        self.assertEqual(r["status"],"OFFLINE_ADMISSION_GUARD_VERIFIED")
        self.assertFalse(r["authorizes_collection"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        self.assertEqual(self.j.path.read_bytes(),before)

    def test_recovered_rejects_stale_digest(self):
        with CaptureLock(self.lock):
            self.j.recover()
        with self.assertRaisesRegex(ValueError,"ADMISSION_JOURNAL_CHANGED"):
            self.check()

    def test_recovered_rejects_even_fresh_digest(self):
        self.j.recover()
        with self.assertRaisesRegex(ValueError,"ADMISSION_NOT_RUNNING"):
            self.check(expected_progress_sha256=self.hash())

    def test_wrong_index(self):
        for i in (1,-1,True):
            with self.assertRaisesRegex(ValueError,"ADMISSION_INDEX_MISMATCH"):
                self.check(index=i)

    def test_late(self):
        with self.assertRaisesRegex(ValueError,"ADMISSION_WINDOW_EXPIRED"):
            self.check(now_ns=(self.plan.start+20)*10**9+1)

    def test_boundary(self):
        self.check(now_ns=(self.plan.start+20)*10**9)

    def test_outside(self):
        for t in ((self.plan.start-1)*10**9,(self.plan.start+900)*10**9):
            with self.assertRaisesRegex(ValueError,"ADMISSION_OUTSIDE_INTERVAL"):
                self.check(now_ns=t)

    def test_temporary_journal(self):
        self.j.path.with_suffix(".tmp").write_bytes(b"partial")
        with self.assertRaisesRegex(ValueError,"UNRESOLVED_JOURNAL_TEMP"):
            self.check()

    def test_missing_journal(self):
        self.j.path.unlink()
        with self.assertRaisesRegex(ValueError,"EXISTING_JOURNAL_REQUIRED"):
            self.check()
        self.assertFalse(self.j.path.exists())

if __name__=="__main__":
    unittest.main()
