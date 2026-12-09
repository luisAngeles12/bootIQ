import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from recursos_disco_intravela_v2 import DiskBudget,DiskLimit,MIB
from almacenar_intravela_v2 import SegmentWriter,verify
from esquema_intravela_v2 import normalize

T=1796800000000000000

def row(i):
    return normalize(json.dumps({"name":"timeSync","msg":T//1000000+i*1000}),
                     ids={},receive_ns=T+i*10**9,monotonic_ns=i*10**9,session="s",sequence=i+1)

class Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.free=100*MIB

    def budget(self,**kw):
        return DiskBudget(min_free=MIB,max_session=16*MIB,metadata_reserve=MIB,
                          usage=lambda p:SimpleNamespace(free=self.free),**kw)

    def test_invalid_limits(self):
        for v in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                DiskBudget(min_free=v)

    def test_invalid_accounting(self):
        with self.assertRaises(ValueError):
            self.budget().check(self.root,stored=-1,raw=0)

    def test_preflight_missing_directory(self):
        r=self.budget().check(self.root/"new"/"child",stored=0,raw=0)
        self.assertEqual(r["free_bytes"],self.free)

    def test_free_reserve(self):
        self.free=2*MIB-1
        with self.assertRaisesRegex(DiskLimit,"DISK_FREE_RESERVE"):
            self.budget().check(self.root,stored=0,raw=0)

    def test_session_budget(self):
        with self.assertRaisesRegex(DiskLimit,"SESSION_DISK_BUDGET"):
            self.budget().check(self.root,stored=15*MIB,raw=1)

    def test_compression_scratch(self):
        b=self.budget()
        b.check(self.root,stored=0,raw=6*MIB)
        with self.assertRaisesRegex(DiskLimit,"SESSION_DISK_BUDGET"):
            b.check(self.root,stored=0,raw=6*MIB,compress=True)

    def test_writer_preflight(self):
        self.free=0
        with self.assertRaises(DiskLimit):
            SegmentWriter(self.root,"s",disk_budget=self.budget())
        self.assertFalse((self.root/"s").exists())

    def test_writer_rechecks_append(self):
        w=SegmentWriter(self.root,"s",disk_budget=self.budget())
        w.append(row(0))
        self.free=0
        with self.assertRaisesRegex(DiskLimit,"DISK_FREE_RESERVE"):
            w.append(row(1))
        with self.assertRaisesRegex(RuntimeError,"WRITER_FAILED"):
            w.finish(complete=True)
        self.assertTrue((w.path/"segment_000001.jsonl.part").exists())
        with self.assertRaises(ValueError):
            verify(w.path)

    def test_writer_rechecks_seal(self):
        w=SegmentWriter(self.root,"s",compression_level=6,disk_budget=self.budget())
        w.append(row(0))
        self.free=0
        with self.assertRaisesRegex(DiskLimit,"DISK_FREE_RESERVE"):
            w.finish(complete=True)
        self.assertTrue((w.path/"segment_000001.jsonl.part").exists())
        with self.assertRaises(ValueError):
            verify(w.path)

    def test_verified_budget_manifest(self):
        b=self.budget()
        w=SegmentWriter(self.root,"s",compression_level=6,max_records=2,disk_budget=b)
        for i in range(5):
            w.append(row(i))
        m=w.finish(complete=True)
        self.assertEqual(verify(w.path),m)
        self.assertEqual(m["disk_policy"],b.policy())
        self.assertEqual(w.stored_bytes,sum(s["stored_bytes"] for s in m["segments"]))
