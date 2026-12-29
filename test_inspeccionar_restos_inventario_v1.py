import gzip
import json
from pathlib import Path
import tempfile
import unittest
from esquema_intravela_v2 import normalize,encode
from normalizar_intravela_v2 import Annotator
from inspeccionar_restos_inventario_v1 import observed_segment,inspect_remaining
from revisar_bloqueos_captura_v1 import audit,digest
from inventariar_fuentes_reversion_v1 import capture_source
from almacenar_intravela_v2 import SegmentWriter
from test_revisar_inventario_pendiente_v1 import fixture,BASE
from test_revisar_inventario_pendiente_v1 import SESSION
from test_revisar_bloqueos_captura_v1 import T


class SegmentObservationTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.p=Path(self.temp.name)/"segment_000001.jsonl.part"
        self.row=Annotator(SESSION).add(normalize(json.dumps({"name":"timeSync","msg":T//10**6}),
               ids={},receive_ns=T,monotonic_ns=1,session=SESSION,sequence=1))

    def tearDown(self):self.temp.cleanup()

    def test_observed_only(self):
        raw=encode(self.row);self.p.write_bytes(raw)
        r=observed_segment(self.p,SESSION)
        self.assertEqual(r["observed_rows"],1)
        self.assertEqual(r["observed_max_timestamp_ns"],T)
        self.assertFalse(r["certified"])
        self.assertEqual(self.p.read_bytes(),raw)

    def test_partial_and_duplicate(self):
        raw=encode(self.row)
        self.p.write_bytes(raw+raw+b'{"partial":')
        r=observed_segment(self.p,SESSION)
        self.assertEqual((r["observed_rows"],r["unresolved_rows"]),(1,2))

    def test_gzip(self):
        p=self.p.with_name("segment_000001.jsonl.gz")
        p.write_bytes(gzip.compress(encode(self.row)))
        self.assertEqual(observed_segment(p,SESSION)["observed_rows"],1)

    def test_gzip_corrupt(self):
        p=self.p.with_name("segment_000001.jsonl.gz")
        p.write_bytes(gzip.compress(encode(self.row))[:-3])
        self.assertEqual(observed_segment(p,SESSION)["inspection"],"SEGMENT_UNRESOLVED")

    def test_event_time_tampered(self):
        self.row["quality"]["event_ns_candidate"]+=1
        self.p.write_bytes(encode(self.row))
        self.assertEqual(observed_segment(self.p,SESSION)["unresolved_rows"],1)

    def test_event_hash_tampered(self):
        self.row["payload"]["server_time_raw"]+=1
        self.p.write_bytes(encode(self.row))
        self.assertEqual(observed_segment(self.p,SESSION)["unresolved_rows"],1)

    def test_integration(self):
        root=Path(self.temp.name)
        w=SegmentWriter(root/BASE,SESSION)
        row=dict(self.row);row.pop("quality")
        w.append(row);w.finish()
        source,_=capture_source(w.path)
        other=root/"data_test"/"diagnostic_report.json"
        other.write_text(json.dumps({"session":SESSION,"secret":"NOT_EXPORTED"}))
        tail=w.path/"segment_000002.jsonl.part"
        row["sequence"]=2
        tail.write_bytes(encode(Annotator(SESSION).add(row)))
        inv=fixture();inv["sources"][0].update(source)
        inv["max_timestamp_ns"]=source["max_timestamp_ns"]
        inv["review"].append(dict(path=other.relative_to(root).as_posix(),reason="UNPARSED_RESEARCH_ARTIFACT"))
        inv["needs_review_count"]+=1
        raw=json.dumps(inv).encode()
        report=audit(inv,root);report["inventory_sha256"]=digest(raw)
        r=inspect_remaining(raw,report,root)
        self.assertEqual(r["segment_counts"],{"UNSEALED_TIMESTAMP_OBSERVATION_ONLY":1})
        self.assertEqual(r["other_counts"],{"JSON_PARSED_UNVERIFIED":1})
        self.assertNotIn("NOT_EXPORTED",json.dumps(r))
        self.assertFalse(r["global_boundary_certified"])
        self.assertEqual(r["resolved_count"],0)
        tail.write_bytes(b"CHANGED")
        self.assertEqual(inspect_remaining(raw,report,root)["capture_review"][0]["inspection"],"CAPTURE_CHANGED_OR_UNRESOLVED")

    def test_wrong_session(self):
        self.p.write_bytes(encode(self.row))
        self.assertEqual(observed_segment(self.p,"pilot_other")["unresolved_rows"],1)

if __name__=="__main__":unittest.main()
