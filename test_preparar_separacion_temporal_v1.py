import json,unittest
from preparar_separacion_temporal_v1 import prepare,check_interval
from auditar_metadatos_temporales_semanticos_v1 import FLAGS,QFLAGS
from revisar_bloqueos_captura_v1 import digest

T=1797972060000000000
H="a"*64
def fixtures():
    inv=dict(**FLAGS,global_boundary_certified=False,review=[dict(path="x",reason="UNPARSED_RESEARCH_ARTIFACT")],sources=[dict(manifest_sha256=H,max_timestamp_ns=T)],max_timestamp_ns=T,needs_review_count=1)
    raw=json.dumps(inv).encode()
    s=dict(**QFLAGS,status="PARTIAL_SEMANTIC_REVIEW_ONLY",input_sha256={"inventory":digest(raw)},review=[dict(path="x",original_reason="UNPARSED_RESEARCH_ARTIFACT")],formal_inventory_review_count=1,known_market_max_ns=T,observed_or_conditional_clock_max_ns=T+10)
    return raw,s

class TestSeparation(unittest.TestCase):
    def guard(self):
        i,s=fixtures();return prepare(i,json.dumps(s).encode())
    def test_guard_remains_sealed(self):
        g=self.guard();self.assertFalse(g["independent_protocol_ready"]);self.assertFalse(g["global_boundary_certified"])
        self.assertGreater(g["strictly_after_ns"],T+10)
    def test_hash_mismatch(self):
        i,s=fixtures();s["input_sha256"]["inventory"]="b"*64
        with self.assertRaises(ValueError):prepare(i,json.dumps(s).encode())
    def test_missing_pending(self):
        i,s=fixtures();s["review"]=[]
        with self.assertRaises(ValueError):prepare(i,json.dumps(s).encode())
    def test_claimed_earlier_boundary(self):
        i,s=fixtures();s["observed_or_conditional_clock_max_ns"]=T-1
        with self.assertRaises(ValueError):prepare(i,json.dumps(s).encode())
    def test_consumed(self):
        g=self.guard();t=g["strictly_after_ns"]
        with self.assertRaises(ValueError):check_interval(g,H,t+1,t+2,t)
    def test_equality(self):
        g=self.guard();t=g["strictly_after_ns"]
        with self.assertRaises(ValueError):check_interval(g,"b"*64,t,t+2,t-1)
    def test_registration(self):
        g=self.guard();t=g["strictly_after_ns"]
        with self.assertRaises(ValueError):check_interval(g,"b"*64,t+1,t+2,t+1)
    def test_metadata_only(self):
        g=self.guard();t=g["strictly_after_ns"]
        r=check_interval(g,"b"*64,t+1,t+2,t)
        self.assertEqual(r["status"],"KNOWN_INTERVAL_ONLY_NO_INDEPENDENCE_CERTIFICATION")
        self.assertFalse(r["authorizes_learning"])

if __name__=="__main__":unittest.main()
