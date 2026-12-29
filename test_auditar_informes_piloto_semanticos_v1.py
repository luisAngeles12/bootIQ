import json,unittest
from auditar_informes_piloto_semanticos_v1 import FLAGS,ASSETS,SIZES,LIMITS,ACTIVITY_LIMITS,PILOT_LIMITS,inspect,timing
from revisar_bloqueos_captura_v1 import digest
S="pilot_"+"a"*32;H="b"*64
def activity():return dict(cpu_percent_one_core=1,cpu_seconds=1,elapsed_seconds=2,error=None,interval_seconds=.1,limitations=ACTIVITY_LIMITS,samples=1)
def failure():return dict(**FLAGS,session=S,status="CAPTURE_INTERRUPTED",accepted=11,ignored=1,written=10,highwater=1,reason="SESSION_LOST",consumer_alive=False,activity=activity(),timing={})
def accepted():return dict(**FLAGS,session=S,status="PILOT_ACCEPTED",activity=activity(),annotation=dict(authorizes_learning=False,authorizes_trades=False,capacity=100,counts={"records":6},deduplication_scope="bounded session cache; no records removed",session=S,timestamp_status="plausibility only; not verified latency"),assets={a:{"messages":1,**dict.fromkeys(SIZES,1)} for a in ASSETS},balance_final=10,balance_initial=10,balance_final_error=None,bytes=10,compression="gzip",initial_balance_source="fresh_query",limitations=PILOT_LIMITS,manifest_sha256=H,queue=dict(accepted=6,ignored=0,written=6,highwater=1),reasons=[],records=6,segments=1,stored_bytes=5,timesync=1,timing={},units={"ns":6})
def run(d,suffix,kind,n):
    raw=json.dumps(d).encode();return inspect(raw,"data_test/"+S+suffix,digest(raw),{H:dict(kind=kind,source=S,records=n)})
class TestPilot(unittest.TestCase):
    def test_accept(self):
        self.assertEqual(run(accepted(),"_audit.json","SEALED_INTRAVELA_DEVELOPMENT",6)["additional_market_records"],0)
    def test_failure(self):
        self.assertEqual(run(failure(),"_failure.json","LOCAL_SEALED_PREFIX",10)["referenced_records"],10)
    def test_wrong_manifest(self):
        with self.assertRaises(ValueError):run(accepted(),"_audit.json","LOCAL_SEALED_PREFIX",6)
    def test_wrong_report_count(self):
        with self.assertRaises(ValueError):run(failure(),"_failure.json","LOCAL_SEALED_PREFIX",9)
    def test_raw_extra(self):
        d=accepted();d["raw_prices"]=[]
        with self.assertRaises(ValueError):run(d,"_audit.json","SEALED_INTRAVELA_DEVELOPMENT",6)
    def test_queue_mismatch(self):
        d=failure();d["accepted"]=12
        with self.assertRaises(ValueError):run(d,"_failure.json","LOCAL_SEALED_PREFIX",10)
    def test_timing_monotonic(self):
        d={"callback_entry_gap":dict(bucket_counts=[0]*10+[1,0,0],bucket_upper_ms=LIMITS,count=1,max_ms=1500,mean_ms=1500,slow_count=1,slow_samples=[dict(start_ns=10,end_ns=1500000010,sequence=None)],slow_samples_truncated=False)}
        timing(d)
        d["callback_entry_gap"]["slow_samples"][0]["end_ns"]=1
        with self.assertRaises(ValueError):timing(d)
if __name__=="__main__":unittest.main()
