import json,unittest
from conciliar_revision_semantica_v1 import check
from auditar_metadatos_temporales_semanticos_v1 import FLAGS,QFLAGS
from revisar_bloqueos_captura_v1 import digest

T=1797600000000000000;H="a"*64;P="data_test/supervisor_"+"b"*32+"/supervisor.json"
def fixture():
    i=dict(**FLAGS,global_boundary_certified=False,max_timestamp_ns=T,sources=[dict(max_timestamp_ns=T)],review=[dict(path=P,reason="UNPARSED_RESEARCH_ARTIFACT")],needs_review_count=1)
    i=json.dumps(i).encode()
    c=dict(**FLAGS,global_boundary_certified=False,status="CLOCK_OBSERVATION_ONLY",input_sha256={"inventory":digest(i)},json_review=[dict(path=P,sha256=H,inspection="JSON_CLOCK_FIELDS_OBSERVED_ONLY")],legacy_clock_review=[])
    c=json.dumps(c).encode()
    r=dict(**QFLAGS,status="PARTIAL_SEMANTIC_REVIEW_ONLY",input_sha256=dict(inventory=digest(i),clocks=digest(c)),formal_inventory_review_count=1,original_review_count=1,known_market_max_ns=T,observed_or_conditional_clock_max_ns=T+1,verified_metadata_count=1,remaining_semantic_review_count=0,counts={"TERMINAL_SUPERVISOR_METADATA_VERIFIED":1},review=[dict(path=P,original_reason="UNPARSED_RESEARCH_ARTIFACT",semantic_status="TERMINAL_SUPERVISOR_METADATA_VERIFIED",max_operational_timestamp_ns=T+1,attempts=1,market_records_claimed=0,sha256=H)])
    return i,c,r

class TestReconcile(unittest.TestCase):
    def test_valid(self):
        i,c,r=fixture();raw=json.dumps(r).encode();d=check(i,c,raw,raw)
        self.assertEqual(d["independently_corroborated_archive_verdicts"],1)
        self.assertFalse(d["global_boundary_certified"])
    def test_hash_mismatch(self):
        i,c,r=fixture();r["review"][0]["sha256"]="c"*64
        with self.assertRaises(ValueError):check(i,c,json.dumps(r).encode())
    def test_review_missing(self):
        i,c,r=fixture();r["review"]=[]
        with self.assertRaises(ValueError):check(i,c,json.dumps(r).encode())
    def test_forged_bound(self):
        i,c,r=fixture();r["observed_or_conditional_clock_max_ns"]=T
        with self.assertRaises(ValueError):check(i,c,json.dumps(r).encode())
    def test_inflated_count(self):
        i,c,r=fixture();r["verified_metadata_count"]=2
        with self.assertRaises(ValueError):check(i,c,json.dumps(r).encode())
    def test_archive_mismatch(self):
        i,c,r=fixture();a=json.dumps(r).encode();r["review"][0]["attempts"]=2
        with self.assertRaises(ValueError):check(i,c,json.dumps(r).encode(),a)
    def test_raw_claim(self):
        i,c,r=fixture();r["review"][0]["market_records_claimed"]=5
        with self.assertRaises(ValueError):check(i,c,json.dumps(r).encode())
if __name__=="__main__":unittest.main()
