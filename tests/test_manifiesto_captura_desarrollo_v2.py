import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from almacenar_intravela_v2 import SegmentWriter, file_digest
from esquema_intravela_v2 import normalize
from plan_captura_desarrollo_v2 import Plan
from manifiesto_captura_desarrollo_v2 import inspect_session, aggregate

class Tests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.plan = Plan()
        self.ns = self.plan.start * 10**9
        self.path = self.root / "pilot_test"
        self.audit_path = self.root / "pilot_test_audit.json"

    def make(self, offset=0, compression=6, complete=True):
        w = SegmentWriter(self.root, "pilot_test", compression_level=compression)
        for i in range(2):
            ts = self.ns + offset + i*10**9
            w.append(normalize(json.dumps({"name":"timeSync","msg":ts//1000000}),
                               ids={}, receive_ns=ts, monotonic_ns=i*10**9,
                               session="pilot_test", sequence=i+1))
        w.finish(complete=complete)
        self.report = dict(status="PILOT_ACCEPTED", session="pilot_test",
                           manifest_sha256=file_digest(self.path/"manifest.json"),
                           records=2, balance_initial=100, balance_final=100,
                           authorizes_trades=False, authorizes_learning=False,
                           evaluation_sealed=True,
                           queue=dict(accepted=3, ignored=1, written=2))
        self.save()

    def save(self):
        self.audit_path.write_text(json.dumps(self.report), encoding="utf-8")

    def test_valid(self):
        self.make()
        e = inspect_session(self.path, self.plan, 0)
        self.assertEqual(e["records"], 2)
        self.assertEqual(e["first_receive_ns"], self.ns)
        r = aggregate([(0,e)], self.plan)
        self.assertEqual(r["verified_blocks"], 1)
        self.assertFalse(r["coverage_certified"])

    def test_wrong_block(self):
        self.make()
        with self.assertRaisesRegex(ValueError,"RECEIPT_OUTSIDE_BLOCK"):
            inspect_session(self.path,self.plan,1)

    def test_cross_boundary(self):
        self.make(offset=899*10**9)
        with self.assertRaisesRegex(ValueError,"RECEIPT_OUTSIDE_BLOCK"):
            inspect_session(self.path,self.plan,0)

    def test_audit_mismatch(self):
        self.make()
        self.report["manifest_sha256"]="0"*64
        self.save()
        with self.assertRaisesRegex(ValueError,"AUDIT_MISMATCH"):
            inspect_session(self.path,self.plan,0)

    def test_balance_mismatch(self):
        self.make()
        self.report["balance_final"]=99
        self.save()
        with self.assertRaisesRegex(ValueError,"BALANCE_UNVERIFIED"):
            inspect_session(self.path,self.plan,0)

    def test_queue_mismatch(self):
        self.make()
        self.report["queue"]["accepted"]=4
        self.save()
        with self.assertRaisesRegex(ValueError,"QUEUE_MISMATCH"):
            inspect_session(self.path,self.plan,0)

    def test_incomplete(self):
        self.make(complete=False)
        with self.assertRaises(ValueError):
            inspect_session(self.path,self.plan,0)

    def test_wrong_compression(self):
        self.make(compression=None)
        with self.assertRaisesRegex(ValueError,"INVALID_COMPRESSION_POLICY"):
            inspect_session(self.path,self.plan,0)

    def test_duplicate(self):
        self.make()
        e=inspect_session(self.path,self.plan,0)
        with self.assertRaisesRegex(ValueError,"DUPLICATE_EVIDENCE"):
            aggregate([(0,e),(0,e)],self.plan)

    def test_total_budget(self):
        self.make()
        e=inspect_session(self.path,self.plan,0)
        e["stored_bytes"]=self.plan.max_total_bytes+1
        with self.assertRaisesRegex(ValueError,"TOTAL_DISK_BUDGET"):
            aggregate([(0,e)],self.plan)

    def test_tampered_segment(self):
        self.make()
        p=next(self.path.glob("*.gz"))
        with p.open("ab") as f:
            f.write(b"tampered")
        with self.assertRaises(ValueError):
            inspect_session(self.path,self.plan,0)

if __name__=="__main__":
    unittest.main()
