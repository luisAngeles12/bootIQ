import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from esquema_intravela_v2 import normalize
from almacenar_intravela_v2 import SegmentWriter, verify

T=1796800000000000000

def row(seq,at=T):
    return normalize(json.dumps({"name":"timeSync","msg":at}),ids={},
                     receive_ns=T,monotonic_ns=seq,session="s",sequence=seq)

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def writer(self,**kwargs):
        w=SegmentWriter(self.root,"s",**kwargs)
        self.addCleanup(lambda: w.file.close() if w.file is not None else None)
        return w

    def complete(self):
        w=self.writer(max_records=2)
        for i in range(1,6):
            w.append(row(i))
        return w,w.finish(complete=True)

    def test_rotation_and_verify(self):
        w,m=self.complete()
        self.assertEqual([s["records"] for s in m["segments"]],[2,2,1])
        self.assertEqual(verify(w.path),m)
        self.assertEqual(m["annotation"]["counts"]["duplicate_in_cache"],4)

    def test_byte_rotation(self):
        w=self.writer(max_bytes=1000)
        for i in range(1,8):
            w.append(row(i))
        m=w.finish(complete=True)
        self.assertGreater(len(m["segments"]),1)
        self.assertEqual(verify(w.path)["records"],7)

    def test_initial_incomplete(self):
        w=self.writer()
        with self.assertRaisesRegex(ValueError,"INVALID_OR_INCOMPLETE_MANIFEST"):
            verify(w.path)

    def test_incomplete_finish(self):
        w=self.writer()
        w.append(row(1))
        self.assertEqual(w.finish()["capture_state"],"INCOMPLETE")
        with self.assertRaises(ValueError):
            verify(w.path)

    def test_empty(self):
        w=self.writer()
        self.assertEqual(w.finish(complete=True)["capture_state"],"INCOMPLETE")

    def test_existing_session(self):
        self.writer()
        with self.assertRaises(FileExistsError):
            self.writer()

    def test_bad_session_name(self):
        for name in ("../x","a/b","","a b"):
            with self.assertRaises(ValueError):
                SegmentWriter(self.root,name)

    def test_bad_limits(self):
        for n in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                self.writer(max_records=n)

    def test_closed(self):
        w,_=self.complete()
        with self.assertRaisesRegex(RuntimeError,"WRITER_UNAVAILABLE"):
            w.append(row(6))

    def test_failed_annotation(self):
        w=self.writer()
        w.append(row(1))
        with self.assertRaises(ValueError):
            w.append(row(1))
        with self.assertRaisesRegex(RuntimeError,"WRITER_FAILED"):
            w.finish(complete=True)
        with self.assertRaises(ValueError):
            verify(w.path)

    def test_large_record(self):
        w=self.writer(max_bytes=1)
        with self.assertRaisesRegex(ValueError,"RECORD_TOO_LARGE"):
            w.append(row(1))
        with self.assertRaises(RuntimeError):
            w.finish(complete=True)

    def test_sync_failure(self):
        w=self.writer()
        w.append(row(1))
        with patch("almacenar_intravela_v2.os.fsync",side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                w.finish(complete=True)
        with self.assertRaises(ValueError):
            verify(w.path)

    def test_missing_segment(self):
        w,m=self.complete()
        (w.path/m["segments"][0]["file"]).unlink()
        with self.assertRaisesRegex(ValueError,"SEGMENT_SET_MISMATCH"):
            verify(w.path)

    def test_extra_partial(self):
        w,_=self.complete()
        (w.path/"extra.part").write_bytes(b"x")
        with self.assertRaisesRegex(ValueError,"SEGMENT_SET_MISMATCH"):
            verify(w.path)

    def test_tamper_record(self):
        w,m=self.complete()
        p=w.path/m["segments"][0]["file"]
        rows=p.read_bytes().splitlines(keepends=True)
        rows[0]=rows[0].replace(b'"duplicate_in_cache":false',b'"duplicate_in_cache":true')
        p.write_bytes(b"".join(rows))
        with self.assertRaisesRegex(ValueError,"ANNOTATION_MISMATCH"):
            verify(w.path)

    def test_tamper_total(self):
        w,m=self.complete()
        m["records"]+=1
        (w.path/"manifest.json").write_text(json.dumps(m),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"MANIFEST_TOTAL_MISMATCH"):
            verify(w.path)

    def test_sealed_manifest_flags(self):
        w,m=self.complete()
        self.assertFalse(m["authorizes_trades"])
        self.assertFalse(m["authorizes_learning"])
        self.assertTrue(m["evaluation_sealed"])

if __name__=="__main__":
    unittest.main()
