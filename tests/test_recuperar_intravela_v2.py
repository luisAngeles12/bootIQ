import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from almacenar_intravela_v2 import SegmentWriter,verify,atomic_json
from esquema_intravela_v2 import normalize
from recuperar_intravela_v2 import inspect

T=1796800000000000000

def row(i):
    return normalize(json.dumps({"name":"timeSync","msg":T//1000000+i*1000}),
        ids={},receive_ns=T+i*10**9,monotonic_ns=i*10**9,session="s",sequence=i+1)

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def writer(self,**kwargs):
        w=SegmentWriter(self.root,"s",**kwargs)
        self.addCleanup(lambda: w.file.close() if w.file is not None else None)
        return w

    def test_empty_prefix(self):
        w=self.writer()
        r=inspect(w.path)
        self.assertEqual(r["capture_state"],"INCOMPLETE")
        self.assertEqual(r["verified_records"],0)

    def test_sealed_prefix_with_tail(self):
        w=self.writer(max_records=2,compression_level=6)
        for i in range(3):
            w.append(row(i))
        w.file.flush()
        before={p.name:p.read_bytes() for p in w.path.iterdir()}
        r=inspect(w.path)
        self.assertEqual(r["verified_records"],2)
        self.assertEqual(r["verified_segments"],1)
        self.assertEqual(r["uncommitted_files"][0]["file"],"segment_000002.jsonl.part")
        self.assertEqual(before,{p.name:p.read_bytes() for p in w.path.iterdir()})
        self.assertFalse(r["authorizes_learning"])
        with self.assertRaises(ValueError):
            verify(w.path)

    def test_complete(self):
        w=self.writer(compression_level=6)
        w.append(row(0))
        w.finish(complete=True)
        self.assertEqual(inspect(w.path)["verified_records"],1)

    def test_corrupt_manifest(self):
        w=self.writer()
        (w.path/"manifest.json").write_text("broken")
        self.assertEqual(inspect(w.path)["capture_state"],"UNVERIFIED")

    def test_missing_committed_segment(self):
        w=self.writer()
        w.append(row(0))
        m=w.finish()
        (w.path/m["segments"][0]["file"]).unlink()
        self.assertEqual(inspect(w.path)["capture_state"],"UNVERIFIED")

    def test_manifest_failure_retains_original(self):
        w=self.writer(compression_level=6)
        w.append(row(0))
        with patch("almacenar_intravela_v2.atomic_json",side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                w.finish(complete=True)
        self.assertTrue((w.path/"segment_000001.jsonl.part").exists())
        self.assertTrue((w.path/"segment_000001.jsonl.gz").exists())
        self.assertEqual(inspect(w.path)["verified_records"],0)

    def test_manifest_written_before_removal(self):
        w=self.writer(compression_level=6)
        w.append(row(0))
        def check(path,value):
            if value["capture_state"]=="INCOMPLETE":
                self.assertTrue((w.path/"segment_000001.jsonl.part").exists())
            return atomic_json(path,value)
        with patch("almacenar_intravela_v2.atomic_json",side_effect=check):
            w.finish(complete=True)
        self.assertFalse((w.path/"segment_000001.jsonl.part").exists())
        self.assertEqual(verify(w.path)["records"],1)
