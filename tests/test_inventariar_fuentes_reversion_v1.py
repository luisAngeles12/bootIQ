import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from inventariar_fuentes_reversion_v1 import inventory,csv_source,timestamp_ns,NS,diagnostic_reason,capture_zip_source
from almacenar_intravela_v2 import SegmentWriter
from recibir_intravela_v2 import Receiver

T=1796800000000000000

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.seed=self.root/"seed.json"
        self.seed.write_text(json.dumps(dict(global_boundary_certified=False,authorizes_trades=False,
                    authorizes_learning=False,sources=[dict(kind="HISTORICAL_M1",source="seed",
                    records=1,manifest_sha256="a"*64,max_timestamp_ns=T)])))
        self.data=self.root/"data_backtest_actual";self.data.mkdir()
    def tearDown(self):self.tmp.cleanup()
    def test_timestamp_units_and_utc(self):
        for n in (T//NS,T//10**6,T//1000,T):
            self.assertEqual(timestamp_ns(n,"timestamp"),T)
        self.assertEqual(timestamp_ns("2026-12-20T10:00:00-04:00","fecha"),timestamp_ns("2026-12-20T14:00:00Z","fecha"))
        self.assertEqual(timestamp_ns("2026-12-20 14:00:00","timestamp_utc"),timestamp_ns("2026-12-20T14:00:00Z","fecha"))
        for t in ("15","2026-12-20","2026-12-20 12:00:00","2026-12-20T12:00:00.123456789Z"):
            with self.assertRaises(ValueError):timestamp_ns(t,"fecha")
    def test_source_boundary_with_candle_padding(self):
        p=self.data/"a.csv"
        p.write_text(f"from,open,close,max,min\n{T//NS},1,1,2,1\n")
        r=csv_source(p)
        self.assertEqual(r["max_timestamp_ns"],T+86400*NS)
        p.write_text(f"from,to,open,close,max,min\n{T//NS},{T//NS+60},1,1,2,1\n")
        self.assertEqual(csv_source(p)["max_timestamp_ns"],T+60*NS)
    def test_scope_and_privacy_metadata_only(self):
        (self.root/"config.py").write_text("SECRET=123")
        (self.root/".env").write_text("TOKEN=456")
        (self.root/"personal.csv").write_text("timestamp,secret\n1796800000,PRIVATE\n")
        (self.data/"a.csv").write_text("timestamp,price\n1796800000,654321\n")
        r=inventory(self.root,self.seed)
        self.assertEqual(r["local_sources_read"],1)
        self.assertFalse(r["global_boundary_certified"])
        self.assertNotIn("654321",json.dumps(r))
        self.assertNotIn("PRIVATE",json.dumps(r))
        self.assertNotIn("config.py",json.dumps(r))
    def test_duplicate_bytes_dont_double_count(self):
        for name in ("a.csv","b.csv"):
            (self.data/name).write_text("timestamp\n1796800000\n")
        r=inventory(self.root,self.seed)
        self.assertEqual(r["duplicate_copies"],1)
        self.assertEqual(len(r["sources"]),2)
    def test_unknown_formats_and_bad_csv_are_review_items(self):
        (self.data/"bad.csv").write_text("fecha\n2026-12-20 12:00:00\n")
        (self.data/"archive.zip").write_bytes(b"not extracted")
        (self.root/"data_prior.zip").write_bytes(b"not extracted")
        r=inventory(self.root,self.seed)
        self.assertEqual(r["needs_review_count"],3)
        self.assertEqual(r["local_sources_read"],0)
    def test_symlink_not_followed(self):
        target=self.root/"private.csv";target.write_text("timestamp\n1796800000\n")
        link=self.data/"link.csv"
        try:link.symlink_to(target)
        except OSError:self.skipTest("symlinks unavailable")
        r=inventory(self.root,self.seed)
        self.assertEqual(r["local_sources_read"],0)
        self.assertEqual(r["review"][0]["reason"],"LINK_SKIPPED")
    def make_capture(self,name,complete):
        writer=SegmentWriter(self.data,name)
        receiver=Receiver(writer,{},10)
        with patch("recibir_intravela_v2.time.time_ns",return_value=T):
            receiver.offer(json.dumps({"name":"timeSync","msg":T//10**6}))
        if not complete:receiver.fail("SESSION_LOST")
        receiver.finish(complete=True)
    def test_complete_and_incomplete_sealed_prefix(self):
        self.make_capture("pilot_complete",True)
        self.make_capture("pilot_incomplete",False)
        r=inventory(self.root,self.seed)
        self.assertEqual(r["local_sources_read"],2)
        self.assertEqual(r["needs_review_count"],1)
        self.assertEqual(r["review"][0]["reason"],"INCOMPLETE_CAPTURE_UNSEALED_SUFFIX")
        self.assertTrue(any(s["kind"]=="LOCAL_SEALED_PREFIX" for s in r["sources"]))


    def test_explicit_history_utc_fields_include_conciliation(self):
        p=self.data/"historial.csv"
        p.write_text("fecha,fecha_apertura_registro_local_utc,fecha_conciliacion_local_utc\n"
                     "2026-12-20T14:00:00Z,2026-12-20T14:00:00Z,2026-12-20T14:02:00Z\n")
        self.assertEqual(csv_source(p)["max_timestamp_ns"],
                         timestamp_ns("2026-12-20T14:02:00Z","fecha"))

    def test_legacy_ambiguous_date_is_not_ignored_even_with_utc_column(self):
        p=self.data/"historial.csv"
        p.write_text("fecha,fecha_conciliacion_local_utc\n"
                     "2026-12-20 10:00:00,2026-12-20T14:02:00Z\n")
        r=inventory(self.root,self.seed)
        self.assertEqual(r["needs_review_count"],1)
        self.assertEqual(r["review"][0]["reason"],
                         "SOURCE_UNRESOLVED:ValueError:UNRESOLVED_TIMEZONE")
        self.assertFalse(r["global_boundary_certified"])

    def test_empty_capture_remains_review_blocker_with_exact_reason(self):
        writer=SegmentWriter(self.data,"pilot_empty")
        writer.finish(complete=False)
        r=inventory(self.root,self.seed)
        self.assertEqual(r["review"][0]["reason"],
                         "CAPTURE_UNRESOLVED:ValueError:NO_SEALED_RECORDS")
        self.assertFalse(r["global_boundary_certified"])

    def test_diagnostic_redacts_arbitrary_exception_text(self):
        self.assertEqual(diagnostic_reason("SOURCE_UNRESOLVED",ValueError("secret token")),
                         "SOURCE_UNRESOLVED:ValueError")

    def make_zip(self,session):
        folder=self.data/session
        archive=self.root/"bootiq_captura_test.zip"
        with zipfile.ZipFile(archive,"w") as z:
            for path in folder.iterdir():
                z.write(path,session+"/"+path.name)
        return archive

    def test_zip_complete_duplicate_is_verified_without_double_count(self):
        self.make_capture("pilot_zip",True)
        a=self.make_zip("pilot_zip")
        r=inventory(self.root,self.seed)
        self.assertEqual(r["duplicate_copies"],1)
        self.assertEqual(len(r["sources"]),2)
        self.assertEqual(r["needs_review_count"],0)
        self.assertFalse(r["global_boundary_certified"])
        self.assertTrue(a.exists())

    def test_zip_incomplete_is_not_promoted(self):
        self.make_capture("pilot_zip",False)
        a=self.make_zip("pilot_zip")
        with self.assertRaisesRegex(ValueError,"ARCHIVE_INCOMPLETE"):
            capture_zip_source(a)

    def test_zip_rejects_extra_and_traversal_members(self):
        self.make_capture("pilot_zip",True)
        a=self.make_zip("pilot_zip")
        with zipfile.ZipFile(a,"a") as z:
            z.writestr("pilot_zip/../escape",b"bad")
        with self.assertRaisesRegex(ValueError,"ARCHIVE_MEMBER_INVALID"):
            capture_zip_source(a)
        self.assertFalse((self.root/"escape").exists())

    def test_zip_tampered_segment_rejected(self):
        self.make_capture("pilot_zip",True)
        folder=self.data/"pilot_zip"
        seg=next(folder.glob("segment_*"))
        seg.write_bytes(seg.read_bytes()+b"bad")
        a=self.make_zip("pilot_zip")
        with self.assertRaises(ValueError):
            capture_zip_source(a)

    def test_zip_invalid_manifest_remains_pending(self):
        a=self.root/"bootiq_captura_invalid.zip"
        with zipfile.ZipFile(a,"w") as z:
            z.writestr("pilot_zip/manifest.json","[]")
        r=inventory(self.root,self.seed)
        self.assertEqual(r["needs_review_count"],1)
        self.assertEqual(r["local_sources_read"],0)
        self.assertFalse(r["global_boundary_certified"])
