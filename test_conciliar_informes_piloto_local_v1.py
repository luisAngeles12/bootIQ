import json,unittest
from unittest.mock import patch
from auditar_metadatos_temporales_semanticos_v1 import QFLAGS
from conciliar_informes_piloto_local_v1 import reconcile

H="a"*64;K="b"*64;SESSION="pilot_"+"c"*32;PATH="data_test/"+SESSION+"_audit.json"
def fixtures():
    i=dict(sources=[dict(manifest_sha256=H,source=SESSION,kind="SEALED_INTRAVELA_DEVELOPMENT",records=10)])
    c=dict(json_review=[dict(path=PATH,sha256=K)])
    s=dict(review=[dict(path=PATH,semantic_status="REVIEW_REQUIRED",original_reason="UNPARSED_RESEARCH_ARTIFACT")])
    row=dict(path=PATH,semantic_status="AGGREGATE_ACCEPTED_PILOT_METADATA_VERIFIED",referenced_manifest_sha256=H,referenced_records=10,sha256=K,additional_market_records=0)
    p=dict(**QFLAGS,status="PILOT_AGGREGATE_METADATA_REVIEW_ONLY",input_sha256={"inventory":H},
           previous_reported_verified=0,additional_metadata_verified=1,total_metadata_reported_or_verified=1,
           remaining_semantic_review=0,formal_inventory_review=1,additional_market_records=0,
           counts={row["semantic_status"]:1},review=[row])
    return i,c,s,p
class TestReconcile(unittest.TestCase):
    def run_fixture(self,i,c,s,p,archive=None):
        with patch("conciliar_informes_piloto_local_v1.check",return_value=dict(input_sha256={"inventory":H},verified_metadata_reported=0,remaining_semantic_review=1,formal_inventory_review=1)):
            return reconcile(*(json.dumps(x).encode() for x in (i,c,s,p)),json.dumps(archive).encode() if archive else None)
    def test_valid(self):
        i,c,s,p=fixtures();r=self.run_fixture(i,c,s,p,p)
        self.assertEqual(r["independently_corroborated_pilot_verdicts"],1)
        self.assertFalse(r["global_boundary_certified"])
    def test_missing(self):
        i,c,s,p=fixtures();p["review"]=[]
        with self.assertRaises(ValueError):self.run_fixture(i,c,s,p)
    def test_unbound_hash(self):
        i,c,s,p=fixtures();p["review"][0]["sha256"]=H
        with self.assertRaises(ValueError):self.run_fixture(i,c,s,p)
    def test_incorrect_count(self):
        i,c,s,p=fixtures();p["review"][0]["referenced_records"]=11
        with self.assertRaises(ValueError):self.run_fixture(i,c,s,p)
    def test_incorrect_kind(self):
        i,c,s,p=fixtures();i["sources"][0]["kind"]="LOCAL_SEALED_PREFIX"
        with self.assertRaises(ValueError):self.run_fixture(i,c,s,p)
    def test_inflated_summary(self):
        i,c,s,p=fixtures();p["additional_metadata_verified"]=2
        with self.assertRaises(ValueError):self.run_fixture(i,c,s,p)
    def test_no_new_market(self):
        i,c,s,p=fixtures();p["review"][0]["additional_market_records"]=1
        with self.assertRaises(ValueError):self.run_fixture(i,c,s,p)
if __name__=="__main__":unittest.main()
