import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from almacenar_intravela_v2 import SegmentWriter,verify,file_digest
from esquema_intravela_v2 import normalize
from auditar_continuidad_intravela_v2 import audit as continuity
from auditar_relojes_intravela_v2 import audit as clocks
from correlacion_pausas_intravela_v2 import audit as pauses
from piloto_intravela_v2 import audit as pilot
from comprimir_intravela_v2 import archive_session

T=1796800000000000000

def row(i):
    return normalize(json.dumps({"name":"timeSync","msg":T//1000000+i*1000}),
                     ids={},receive_ns=T+i*10**9,monotonic_ns=i*10**9,session="s",sequence=i+1)

class Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def make(self,level=6,**kwargs):
        w=SegmentWriter(self.root,"s",compression_level=level,**kwargs)
        for i in range(5):
            w.append(row(i))
        return w,w.finish(complete=True)

    def test_rotation_and_verify(self):
        w,m=self.make(max_records=2)
        self.assertEqual([s["records"] for s in m["segments"]],[2,2,1])
        self.assertEqual(verify(w.path),m)
        self.assertEqual(m["compression"],"gzip")
        for s in m["segments"]:
            p=w.path/s["file"]
            self.assertEqual(p.stat().st_size,s["stored_bytes"])
            self.assertEqual(file_digest(p),s["stored_sha256"])
        self.assertEqual(len(list(w.path.iterdir())),4)

    def test_exact_bytes(self):
        w,m=self.make()
        plain=SegmentWriter(self.root/"plain","s")
        for i in range(5):
            plain.append(row(i))
        p=plain.finish(complete=True)
        self.assertEqual(gzip.decompress((w.path/m["segments"][0]["file"]).read_bytes()),
                         (plain.path/p["segments"][0]["file"]).read_bytes())
        self.assertEqual(m["annotation"],p["annotation"])

    def test_readers(self):
        w,m=self.make()
        self.assertEqual(continuity(w.path)["overall"]["records"],5)
        self.assertEqual(clocks(w.path)["groups"]["timeSync"]["records"],5)
        self.assertEqual(pauses(w.path)["records"],5)
        a=pilot(w.path,10,10)
        self.assertEqual(a["timesync"],5)
        self.assertEqual(a["stored_bytes"],m["segments"][0]["stored_bytes"])

    def test_invalid_level(self):
        for level in (0,10,True,1.5):
            with self.assertRaises(ValueError):
                SegmentWriter(self.root,"s",compression_level=level)

    def test_corrupted_storage(self):
        w,m=self.make()
        p=w.path/m["segments"][0]["file"]
        p.write_bytes(p.read_bytes()+b"x")
        with self.assertRaisesRegex(ValueError,"COMPRESSED_STORAGE_MISMATCH"):
            verify(w.path)

    def test_failed_compression_retains_raw(self):
        w=SegmentWriter(self.root,"s",compression_level=6)
        w.append(row(0))
        with patch("almacenar_intravela_v2.compress_sealed",side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                w.finish(complete=True)
        self.assertTrue((w.path/"segment_000001.jsonl.part").exists())
        with self.assertRaises(ValueError):
            verify(w.path)

    def test_no_recompression(self):
        w,_=self.make()
        with self.assertRaisesRegex(ValueError,"SOURCE_ALREADY_COMPRESSED"):
            archive_session(w.path,self.root/"archive")

    def test_incomplete(self):
        w=SegmentWriter(self.root,"s",compression_level=6)
        w.append(row(0))
        w.finish()
        with self.assertRaises(ValueError):
            verify(w.path)
