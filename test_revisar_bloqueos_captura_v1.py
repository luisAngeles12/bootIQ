import json
from pathlib import Path
import tempfile
import unittest
from almacenar_intravela_v2 import SegmentWriter
from esquema_intravela_v2 import normalize
from inventariar_fuentes_reversion_v1 import capture_source
from revisar_bloqueos_captura_v1 import audit, inspect_capture, inspect_history
from test_revisar_inventario_pendiente_v1 import fixture, SESSION

T = 1796800000000000000


class BlockersTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root/"data_test"/SESSION
        self.row = {"path":self.path.relative_to(self.root).as_posix(),
                    "known_manifest_sha256":None,"known_records":0,
                    "known_max_timestamp_ns":None}

    def tearDown(self):
        self.temp.cleanup()

    def make(self, *, empty=False, complete=False):
        w=SegmentWriter(self.path.parent,SESSION)
        if not empty:
            row=normalize(json.dumps({"name":"timeSync","msg":T//10**6}),ids={},
                          receive_ns=T,monotonic_ns=1,session=SESSION,sequence=1)
            w.append(row)
        w.finish(complete=complete)

    def test_real_sealed_prefix_and_unsealed_tail(self):
        self.make()
        (self.path/"segment_000002.jsonl.part").write_bytes(b"unverified secret")
        source,_=capture_source(self.path)
        self.row.update(known_manifest_sha256=source["manifest_sha256"],
                        known_max_timestamp_ns=source["max_timestamp_ns"],known_records=source["records"])
        result=inspect_capture(self.root,self.row)
        self.assertEqual(result["inspection"],"SEALED_PREFIX_REVERIFIED")
        self.assertEqual(result["verified_records"],1)
        self.assertEqual(result["unsealed_segment_file_count"],1)
        self.assertNotIn("secret",json.dumps(result))
        self.assertEqual((self.path/"segment_000002.jsonl.part").read_bytes(),b"unverified secret")

    def test_empty_prefix(self):
        self.make(empty=True)
        result=inspect_capture(self.root,self.row)
        self.assertEqual(result["inspection"],"EMPTY_SEALED_PREFIX_VERIFIED")
        self.assertEqual(result["verified_records"],0)

    def test_missing_manifest(self):
        self.path.mkdir(parents=True)
        (self.path/"segment_000001.jsonl.gz").write_bytes(b"unknown")
        r=inspect_capture(self.root,self.row)
        self.assertEqual(r["inspection"],"MANIFEST_ABSENT")
        self.assertEqual(r["unverified_segment_files"],1)

    def test_changed_known_manifest(self):
        self.make()
        self.row["known_manifest_sha256"]="0"*64
        self.assertEqual(inspect_capture(self.root,self.row)["inspection"],"KNOWN_PREFIX_METADATA_CHANGED")

    def test_tampered_segment(self):
        self.make()
        next(self.path.glob("segment_*")).write_bytes(b"bad")
        self.assertEqual(inspect_capture(self.root,self.row)["inspection"],"CAPTURE_STILL_UNRESOLVED")

    def test_complete_reverified(self):
        self.make(complete=True)
        self.assertEqual(inspect_capture(self.root,self.row)["inspection"],"COMPLETE_CAPTURE_REVERIFIED")

    def test_link_refused(self):
        self.make()
        link=self.path/"segment_000002.jsonl.part"
        try:link.symlink_to(self.path/"manifest.json")
        except OSError:self.skipTest("symlinks unavailable")
        self.assertEqual(inspect_capture(self.root,self.row)["inspection"],"CAPTURE_STILL_UNRESOLVED")

    def test_history_timestamp_only(self):
        p=self.root/"historial_bot.csv"
        p.write_text("fecha,fecha_conciliacion_local_utc,secret\n2026-12-20 10:00:00,2026-12-20T14:02:00Z,PRIVATE\n")
        r=inspect_history(self.root)
        self.assertEqual(r["inspection"],"HISTORY_TIMESTAMP_PROFILE_ONLY")
        self.assertEqual(r["ambiguous_timezone_cells"],1)
        self.assertEqual(r["valid_timestamp_cells"],1)
        self.assertNotIn("PRIVATE",json.dumps(r))

    def test_inventory_only_never_certifies(self):
        inv=fixture()
        inv["sources"][0]["records"]=1
        r=audit(inv)
        self.assertEqual(r["target_count"],1)
        self.assertEqual(r["known_prefix_records"],1)
        self.assertFalse(r["global_boundary_certified"])
        self.assertEqual(r["resolved_count"],0)


if __name__=="__main__":
    unittest.main()
