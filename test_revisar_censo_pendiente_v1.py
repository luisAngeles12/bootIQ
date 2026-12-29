import json,unittest
from revisar_censo_pendiente_v1 import schema,diff_sources
H="a"*64;K="b"*64
def source(h=H,n=1):
    return dict(manifest_sha256=h,records=n,max_timestamp_ns=1797972060000000000,kind="SEALED_INTRAVELA_DEVELOPMENT",source="data_test")
def inv(sources,review=()):
    return dict(sources=sources,review=list(review))
class TestCensus(unittest.TestCase):
    def test_schema_redacts_values(self):
        d=schema(json.dumps({"status":"STOP_TIMEOUT","balance":345.67,"password":"private","raw":[1,2],"reason":"CAPTURE_PROCESS_GAP"}).encode())
        self.assertEqual(d["safe_enums"],{"status":"STOP_TIMEOUT","reason":"CAPTURE_PROCESS_GAP"})
        self.assertNotIn("password",d["top_level_fields"])
        self.assertEqual(d["top_level_fields"]["balance"],"number")
        self.assertNotIn("345.67",str(d))
    def test_bad_json(self):
        with self.assertRaises(ValueError):schema(b'{"status":1,"status":2}')
    def test_diff_retains_seed(self):
        a=inv([source()]);b=inv([source(),source(K)])
        self.assertEqual(diff_sources(a,b)["new_source_count"],1)
    def test_no_missing_prior(self):
        with self.assertRaises(ValueError):diff_sources(inv([source()]),inv([source(K)]))
    def test_no_changed_prior(self):
        with self.assertRaises(ValueError):diff_sources(inv([source()]),inv([source(n=2)]))
    def test_absent_review_not_closed(self):
        a=inv([source()],[dict(path="x",reason="y")]);b=inv([source()])
        self.assertEqual(diff_sources(a,b)["old_review_entries_not_reported_in_fresh_scan"],[dict(path="x",reason="y")])
if __name__=="__main__":unittest.main()
