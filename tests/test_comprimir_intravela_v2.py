import gzip
import json
import tempfile
import unittest
from pathlib import Path
from almacenar_intravela_v2 import SegmentWriter
from esquema_intravela_v2 import normalize
from comprimir_intravela_v2 import archive_session,verify_archive,expanded,digest

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        w=SegmentWriter(self.root/"raw","s",max_records=2)
        t=1796800000000000000
        for i in range(5):
            w.append(normalize(json.dumps({"name":"timeSync","msg":t//10**6}),
                ids={},receive_ns=t,monotonic_ns=i,session="s",sequence=i+1))
        w.finish(complete=True)
        self.src=w.path
        self.dst=self.root/"gzip"
        self.arc=self.dst/"s"

    def test_roundtrip(self):
        before={p.name:digest(p) for p in self.src.iterdir()}
        r=archive_session(self.src,self.dst)
        self.assertEqual(r,verify_archive(self.src,self.arc))
        self.assertEqual(r["records"],5)
        self.assertEqual(len(r["segments"]),3)
        for e in r["segments"]:
            self.assertEqual(gzip.decompress((self.arc/e["file"]).read_bytes()),
                             (self.src/e["file"][:-3]).read_bytes())
        self.assertEqual(before,{p.name:digest(p) for p in self.src.iterdir()})
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])

    def test_overwrite_blocked(self):
        archive_session(self.src,self.dst)
        with self.assertRaises(FileExistsError):
            archive_session(self.src,self.dst)

    def test_inside_source(self):
        with self.assertRaisesRegex(ValueError,"ARCHIVE_INSIDE_SOURCE"):
            archive_session(self.src,self.src/"nested")

    def test_invalid_level(self):
        for n in (0,10,True,1.5):
            with self.assertRaises(ValueError):
                archive_session(self.src,self.dst,level=n)

    def test_corrupted_gzip(self):
        r=archive_session(self.src,self.dst)
        p=self.arc/r["segments"][0]["file"]
        p.write_bytes(p.read_bytes()+b"x")
        with self.assertRaisesRegex(ValueError,"ARCHIVE_INTEGRITY"):
            verify_archive(self.src,self.arc)

    def test_extra_file(self):
        archive_session(self.src,self.dst)
        (self.arc/"extra.part").touch()
        with self.assertRaisesRegex(ValueError,"ARCHIVE_FILE_SET"):
            verify_archive(self.src,self.arc)

    def test_missing_file(self):
        r=archive_session(self.src,self.dst)
        (self.arc/r["segments"][0]["file"]).unlink()
        with self.assertRaisesRegex(ValueError,"ARCHIVE_FILE_SET"):
            verify_archive(self.src,self.arc)

    def test_bad_manifest_hash(self):
        r=archive_session(self.src,self.dst)
        r["source_manifest_sha256"]="0"*64
        (self.arc/"archive.json").write_text(json.dumps(r),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"ARCHIVE_PROVENANCE"):
            verify_archive(self.src,self.arc)

    def test_bad_totals(self):
        r=archive_session(self.src,self.dst)
        r["records"]+=1
        (self.arc/"archive.json").write_text(json.dumps(r),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"ARCHIVE_TOTALS"):
            verify_archive(self.src,self.arc)

    def test_incomplete(self):
        w=SegmentWriter(self.root/"raw","incomplete")
        w.finish()
        with self.assertRaises(ValueError):
            archive_session(w.path,self.dst)

    def test_expansion_bound(self):
        p=self.root/"bound.gz"
        p.write_bytes(gzip.compress(b"abc"))
        with self.assertRaisesRegex(ValueError,"EXPANDED_LIMIT"):
            expanded(p,2)
