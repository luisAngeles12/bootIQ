import copy
import json
import unittest
from conciliar_restos_inventario_v1 import reconcile_rest
from revisar_bloqueos_captura_v1 import audit,digest
from test_revisar_inventario_pendiente_v1 import fixture,HASH

T=1796800000000000000

class RestTest(unittest.TestCase):
    def setUp(self):
        inv=fixture();inv["sources"][0].update(records=10,max_timestamp_ns=T)
        inv["max_timestamp_ns"]=T
        inv["review"].append(dict(path="data_test/other.json",reason="UNPARSED_RESEARCH_ARTIFACT"))
        inv["needs_review_count"]+=1
        self.raw=json.dumps(inv).encode()
        b=audit(inv);b["inventory_sha256"]=digest(self.raw)
        b["review"][0].update(inspection="SEALED_PREFIX_REVERIFIED",manifest_sha256=HASH,
            verified_records=10,sealed_segment_count=1,unsealed_segment_file_count=1,unsealed_segment_bytes=100,unknown_file_count=0)
        b["counts"]={"SEALED_PREFIX_REVERIFIED":1}
        self.block=json.dumps(b).encode()
        self.r=dict(status="REMAINING_ARTIFACT_DIAGNOSTIC_ONLY",global_boundary_certified=False,
            authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,resolved_count=0,
            capture_count=1,segment_counts={"UNSEALED_TIMESTAMP_OBSERVATION_ONLY":1},
            other_counts={"JSON_PARSED_UNVERIFIED":1},
            input_sha256={"inventory":digest(self.raw),"diagnostic":digest(self.block)},
            capture_review=[dict(path=b["review"][0]["path"],inspection="EXTRA_SEGMENTS_PROFILED",
                segments=[dict(file="segment_000002.jsonl.part",inspection="UNSEALED_TIMESTAMP_OBSERVATION_ONLY",
                    sha256="a"*64,observed_rows=2,unresolved_rows=0,observed_max_timestamp_ns=T+1,certified=False)])],
            other_review=[dict(path="data_test/other.json",disposition="REVIEW_REQUIRED",
                inspection="JSON_PARSED_UNVERIFIED",sha256="b"*64,matching_session_refs=[],matching_manifest_refs=[HASH])])

    def test_reconcile_timestamp_does_not_certify(self):
        r=reconcile_rest(self.raw,self.block,self.r)
        self.assertEqual(r["combined_observed_max_timestamp_ns"],T+1)
        self.assertEqual(r["observed_rows"],2)
        self.assertFalse(r["global_boundary_certified"])

    def test_wrong_report_hash(self):
        self.r["input_sha256"]["diagnostic"]="0"*64
        with self.assertRaisesRegex(ValueError,"INPUT_HASH_MISMATCH"):reconcile_rest(self.raw,self.block,self.r)

    def test_duplicate_capture(self):
        self.r["capture_review"].append(copy.deepcopy(self.r["capture_review"][0]))
        with self.assertRaisesRegex(ValueError,"CAPTURE_SET_MISMATCH"):reconcile_rest(self.raw,self.block,self.r)

    def test_unsafe_certification(self):
        self.r["capture_review"][0]["segments"][0]["certified"]=True
        with self.assertRaisesRegex(ValueError,"UNSAFE_SEGMENT"):reconcile_rest(self.raw,self.block,self.r)

    def test_unknown_reference(self):
        self.r["other_review"][0]["matching_manifest_refs"]=["0"*64]
        with self.assertRaisesRegex(ValueError,"UNKNOWN_REFERENCE"):reconcile_rest(self.raw,self.block,self.r)

    def test_false_timestamp(self):
        self.r["capture_review"][0]["segments"][0]["observed_max_timestamp_ns"]=True
        with self.assertRaisesRegex(ValueError,"INVALID_TIMESTAMP_BOUND"):reconcile_rest(self.raw,self.block,self.r)

if __name__=="__main__":unittest.main()
