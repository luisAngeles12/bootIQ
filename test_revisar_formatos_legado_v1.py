import gzip
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from almacenar_intravela_v2 import SegmentWriter
from esquema_intravela_v2 import normalize
from inventariar_fuentes_reversion_v1 import capture_source
from revisar_formatos_legado_v1 import inspect_zip,match_segment,observe_dates,source_session
from revisar_bloqueos_captura_v1 import digest
from test_revisar_inventario_pendiente_v1 import SESSION
from test_revisar_bloqueos_captura_v1 import T


class LegacyTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        w=SegmentWriter(self.root/"data",SESSION)
        w.append(normalize(json.dumps({"name":"timeSync","msg":T//10**6}),ids={},receive_ns=T,monotonic_ns=1,session=SESSION,sequence=1))
        w.finish(complete=True);self.p=w.path
        source,_=capture_source(self.p);source["source"]=self.p.relative_to(self.root).as_posix()
        self.inv={"sources":[source]};self.known={source["manifest_sha256"]:source}
        self.zip=self.root/"test.zip"

    def tearDown(self):self.tmp.cleanup()

    def make_zip(self,*,bad=False,omit=False,extra=False):
        with zipfile.ZipFile(self.zip,"w") as z:
            z.write(self.p/"manifest.json","pilot/manifest.json")
            if not omit:
                z.writestr("pilot/segment_000001.jsonl",b"changed" if bad else (self.p/"segment_000001.jsonl").read_bytes())
            if extra:z.writestr("history.csv","fecha,secret\n2026-12-20T12:00:00Z,do-not-export\n")

    def test_complete_known_zip(self):
        self.make_zip()
        r=inspect_zip(self.zip,self.known,set())
        self.assertTrue(r["all_members_previously_known_or_observed"])
        self.assertEqual(r["member_counts"]["EXACT_KNOWN_SEGMENT_BYTES"],1)

    def test_legacy_seed_without_session(self):
        self.make_zip()
        for source in self.known.values():source.pop("session")
        r=inspect_zip(self.zip,self.known,set())
        self.assertTrue(r["all_members_previously_known_or_observed"])

    def test_conflicting_seed_session_is_rejected(self):
        source=next(iter(self.known.values())).copy()
        source["session"]="pilot_"+"b"*32
        with self.assertRaisesRegex(ValueError,"AMBIGUOUS_SEED_SESSION"):
            source_session(source)

    def test_changed_segment(self):
        self.make_zip(bad=True)
        r=inspect_zip(self.zip,self.known,set())
        self.assertFalse(r["all_members_previously_known_or_observed"])
        self.assertEqual(r["missing_or_mismatched_segments"],1)

    def test_missing_segment(self):
        self.make_zip(omit=True)
        self.assertFalse(inspect_zip(self.zip,self.known,set())["all_members_previously_known_or_observed"])

    def test_unknown_extra_profile(self):
        self.make_zip(extra=True)
        r=inspect_zip(self.zip,self.known,set())
        self.assertFalse(r["all_members_previously_known_or_observed"])
        self.assertEqual(r["unknown_member_timestamp_profiles"][0]["valid_timestamp_cells"],1)
        self.assertNotIn("do-not-export",json.dumps(r))

    def test_zip_traversal(self):
        with zipfile.ZipFile(self.zip,"w") as z:z.writestr("../escape.csv","private")
        with self.assertRaises(ValueError):inspect_zip(self.zip,self.known,set())

    def test_compressed_orphan_matches_original(self):
        p=self.root/"archive"/SESSION/"segment_000001.jsonl.gz";p.parent.mkdir(parents=True)
        p.write_bytes(gzip.compress((self.p/"segment_000001.jsonl").read_bytes()))
        r=match_segment(self.root,p.relative_to(self.root).as_posix(),digest(p.read_bytes()),self.inv)
        self.assertEqual(r["inspection"],"EXACT_KNOWN_RAW_SEGMENT")
        self.assertEqual(len(r["matching_segments"]),1)

    def test_changed_observed_segment_rejected(self):
        p=self.p/"segment_000001.jsonl"
        with self.assertRaisesRegex(ValueError,"OBSERVED_SEGMENT_CHANGED"):
            match_segment(self.root,p.relative_to(self.root).as_posix(),"0"*64,self.inv)

    def test_history_ambiguous_not_guessed(self):
        r=observe_dates(b"fecha,secret\n2026-12-20 12:00:00,no-export\n","csv")
        self.assertEqual(r["ambiguous_timestamp_cells"],1)
        self.assertIsNone(r["observed_max_timestamp_ns"])
        self.assertNotIn("no-export",json.dumps(r))

    def test_jsonl_bad_line(self):
        r=observe_dates(b'{"timestamp":1797972060}\n{bad','jsonl')
        self.assertEqual(r["unresolved_timestamp_or_line_count"],1)
        self.assertEqual(r["observed_max_timestamp_ns"],1797972060000000000)

if __name__=="__main__":unittest.main()
