import unittest,json
from unittest.mock import patch
from conciliar_censo_pendiente_v1 import check_census
from auditar_metadatos_temporales_semanticos_v1 import FLAGS,QFLAGS
from revisar_bloqueos_captura_v1 import digest
from revisar_censo_pendiente_v1 import diff_sources

H="a"*64;T=1797972060000000000;P="data_test/progress.json"
def encode(d):return json.dumps(d).encode()
def fixture():
    old=dict(**FLAGS,global_boundary_certified=False,review=[dict(path=P,reason="UNPARSED_RESEARCH_ARTIFACT")],sources=[dict(manifest_sha256=H,records=1,max_timestamp_ns=T,kind="HISTORICAL_M1",source="x")])
    fresh=dict(old,status="LOCAL_SOURCE_INVENTORY_REVIEW_REQUIRED",needs_review_count=1,max_timestamp_ns=T,local_sources_read=1)
    b={};r={"capture_review":[dict(path="data_test/pilot_x",segments=[dict(observed_rows=4,unresolved_rows=0)])]}
    c=dict(input_sha256=dict(capture_diagnostic=digest(encode(b)),rest_diagnostic=digest(encode(r))),json_review=[dict(path=P,sha256=H)])
    prior=dict(input_sha256={"inventory":H},total_metadata_reported_or_verified=0,formal_inventory_review=1,remaining_semantic_review=1,remaining=[dict(path=P,reason="UNPARSED_RESEARCH_ARTIFACT")],remaining_reasons={"UNPARSED_RESEARCH_ARTIFACT":1})
    d=dict(**QFLAGS,status="FRESH_SCOPED_CENSUS_ONLY",input_sha256=dict(**prior["input_sha256"],capture_diagnostic=digest(encode(b)),rest_diagnostic=digest(encode(r))),
           prior_metadata_reported=0,prior_formal_review=1,prior_remaining_semantic_review=1,
           fresh_inventory=fresh,source_diff=diff_sources(old,fresh),fresh_known_market_max_ns=T,
           profiles=[dict(path=P,reason="UNPARSED_RESEARCH_ARTIFACT",inspection="EXACT_JSON_SCHEMA_PROFILE_ONLY",sha256=H,root_type="object",top_level_fields={"status":"string"},safe_enums={"status":"RUNNING"})],
           profile_counts={"EXACT_JSON_SCHEMA_PROFILE_ONLY":1},
           prior_tail_rechecks=[dict(path="data_test/pilot_x",unchanged_observation=True,previous_segment_count=1,fresh_segment_count=1,fresh_observed_rows=4,fresh_unresolved_rows=0)],tail_observation_unchanged_count=1)
    return prior,old,c,b,r,d

class TestCensus(unittest.TestCase):
    def validate(self,prior,old,c,b,r,d):
        with patch("conciliar_censo_pendiente_v1.reconcile",return_value=prior),patch("conciliar_censo_pendiente_v1.reconcile_rest"):
            return check_census(encode(old),encode(c),b"{}",b"{}",encode(b),encode(r),encode(d))
    def test_valid(self):
        x=self.validate(*fixture());self.assertEqual(x["reported_rows_in_unchanged_tails"],4);self.assertFalse(x["global_boundary_certified"])
    def test_wrong_hash(self):
        f=fixture();f[-1]["profiles"][0]["sha256"]="b"*64
        with self.assertRaises(ValueError):self.validate(*f)
    def test_wrong_tail(self):
        f=fixture();f[-1]["prior_tail_rechecks"][0]["fresh_observed_rows"]=5
        with self.assertRaises(ValueError):self.validate(*f)
    def test_wrong_source_diff(self):
        f=fixture();f[-1]["source_diff"]["new_source_count"]=1
        with self.assertRaises(ValueError):self.validate(*f)
    def test_missing_profile(self):
        f=fixture();f[-1]["profiles"]=[]
        with self.assertRaises(ValueError):self.validate(*f)
    def test_sensitive_key(self):
        f=fixture();f[-1]["profiles"][0]["top_level_fields"]["password"]="string"
        with self.assertRaises(ValueError):self.validate(*f)
if __name__=="__main__":unittest.main()
