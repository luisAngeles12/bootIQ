import json
import unittest
from consolidar_evidencia_inventario_v1 import consolidate
from revisar_inventario_pendiente_v1 import triage
from revisar_bloqueos_captura_v1 import digest
import test_conciliar_restos_inventario_v1 as rest_test


class CoverageTest(unittest.TestCase):
    def setUp(self):
        sample=rest_test.RestTest();sample.setUp()
        self.raw=sample.raw;self.block=sample.block;self.rest=json.dumps(sample.r).encode()
        self.meta=json.dumps(triage(json.loads(self.raw))).encode()
        c=sample.r["capture_review"][0];s=c["segments"][0];h=json.loads(self.raw)["sources"][0]["manifest_sha256"]
        self.legacy=dict(status="LEGACY_DUPLICATE_AND_TIMESTAMP_DIAGNOSTIC_ONLY",
            global_boundary_certified=False,authorizes_trades=False,authorizes_learning=False,
            evaluation_sealed=True,resolved_count=0,
            input_sha256={k:digest(v) for k,v in dict(inventory=self.raw,capture_diagnostic=self.block,
                                                     rest_diagnostic=self.rest,metadata=self.meta).items()},
            segment_counts={"EXACT_KNOWN_RAW_SEGMENT":1},legacy_counts={},legacy_review=[],
            segment_review=[dict(path=c["path"]+"/"+s["file"],inspection="EXACT_KNOWN_RAW_SEGMENT",
              matching_segments=[dict(manifest_sha256=h,file="segment_000001.jsonl")],
              observed_sha256=s["sha256"],disposition="REVIEW_REQUIRED")])

    def run_ledger(self):return consolidate(self.raw,self.block,self.rest,self.meta,self.legacy)

    def test_duplicate_accounted_but_no_global_closure(self):
        r=self.run_ledger()
        self.assertEqual(r["duplicate_observed_rows"],2)
        self.assertEqual(r["visible_capture_raw_bytes_accounted"],1)
        self.assertEqual(r["resolved_count"],0)
        self.assertFalse(r["authorizes_trades"])

    def test_hash_mismatch(self):
        self.legacy["segment_review"][0]["observed_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"SEGMENT_HASH_MISMATCH"):self.run_ledger()

    def test_unknown_source_match(self):
        self.legacy["segment_review"][0]["matching_segments"][0]["manifest_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"SOURCE_REFERENCE_MISMATCH"):self.run_ledger()

    def test_novel_tail_kept_separate(self):
        self.legacy["segment_review"][0].update(inspection="NO_EXACT_RAW_SEGMENT_MATCH",matching_segments=[])
        self.legacy["segment_counts"]={"NO_EXACT_RAW_SEGMENT_MATCH":1}
        r=self.run_ledger()
        self.assertEqual(r["observed_rows_without_exact_match_or_unresolved"],2)
        self.assertEqual(r["visible_capture_raw_bytes_accounted"],0)

if __name__=="__main__":unittest.main()
