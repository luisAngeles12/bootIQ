import unittest
import json
from auditar_metadatos_temporales_semanticos_v1 import supervisor,failed_audit,quarantine_plan,inspect,FLAGS,QFLAGS,run
from revisar_bloqueos_captura_v1 import digest
from tempfile import TemporaryDirectory
from pathlib import Path

SUP="data_test/supervisor_"+"a"*32+"/supervisor.json"
PILOT="pilot_"+"b"*32
AUD="data_test/"+PILOT+"_audit.json"
PLAN="data_intravela_cuarentena_v1/plan.json"
T=1797600000000000000
H="a"*64

def report():
    return dict(**FLAGS,status="ACCEPTED",attempts=[dict(attempt=1,directory="attempt_01",started_ns=T,ended_ns=T+100,returncode=0,outcome="ACCEPTED")])

class TestSemantic(unittest.TestCase):
    def test_terminal(self):
        self.assertEqual(supervisor(report(),SUP)["max_operational_timestamp_ns"],T+100)
    def test_monotonic_not_epoch(self):
        d=report();d["attempts"][0]["started_ns"]=1000
        with self.assertRaises(ValueError):supervisor(d,SUP)
    def test_reversed_time(self):
        d=report();d["attempts"][0]["ended_ns"]=T-1
        with self.assertRaises(ValueError):supervisor(d,SUP)
    def test_unknown_nested_payload(self):
        d=report();d["attempts"][0]["raw_prices"]=[]
        with self.assertRaises(ValueError):supervisor(d,SUP)
    def test_running_not_verified(self):
        d=report();d["status"]="RUNNING"
        with self.assertRaises(ValueError):supervisor(d,SUP)
    def test_terminal_mismatch(self):
        d=report();d["status"]="STOP_TIMEOUT"
        with self.assertRaises(ValueError):supervisor(d,SUP)
    def test_accepted_nonzero(self):
        d=report();d["attempts"][0]["returncode"]=1
        with self.assertRaises(ValueError):supervisor(d,SUP)
    def test_retry(self):
        d=report();d["attempts"][0].update(outcome="RETRY_CONNECTION_LOST",returncode=1,retry_delay_seconds=5)
        d["attempts"].append(dict(attempt=2,directory="attempt_02",started_ns=T+101,ended_ns=T+200,outcome="ACCEPTED",returncode=0))
        self.assertEqual(supervisor(d,SUP)["attempts"],2)
    def test_failed_audit(self):
        d=dict(**FLAGS,status="PILOT_FAILED",session=PILOT,error_type="RuntimeError")
        self.assertEqual(failed_audit(d,AUD)["market_records_claimed"],0)
        d["extra"]=1
        with self.assertRaises(ValueError):failed_audit(d,AUD)
    def test_plan(self):
        d=dict(**QFLAGS,capture_seconds=14400,capture_timeout=15000,created_at=1797957601,prior_max_timestamp_ns=T,protocol="EXPLORATORY_QUARANTINE_V1",slot=dict(day="2026-12-22",start=1797957541,end=1797979141),prior_manifest_sha256=[H],code_sha256={"inventario-complementariedad-visible.json":H,"x.py":H})
        self.assertEqual(quarantine_plan(d,PLAN,{H:{"max_timestamp_ns":T}})["max_operational_timestamp_ns"],1797979141000000000)
        d["prior_max_timestamp_ns"]-=1
        with self.assertRaises(ValueError):quarantine_plan(d,PLAN,{H:{"max_timestamp_ns":T}})
    def test_changed_bytes(self):
        with self.assertRaises(ValueError):inspect(b"{}",SUP,H,{})
    def test_duplicate_json(self):
        raw=b'{"status":"ACCEPTED","status":"STOP_TIMEOUT"}'
        with self.assertRaises(ValueError):inspect(raw,SUP,digest(raw),{})
    def test_run_keeps_original_review(self):
        raw=json.dumps(report()).encode();inv=json.dumps(dict(**FLAGS,global_boundary_certified=False,review=[dict(path=SUP,reason="UNPARSED_RESEARCH_ARTIFACT")],sources=[dict(manifest_sha256=H,max_timestamp_ns=T)],needs_review_count=1,max_timestamp_ns=T)).encode()
        clocks=json.dumps(dict(**FLAGS,global_boundary_certified=False,status="CLOCK_OBSERVATION_ONLY",input_sha256={"inventory":digest(inv)},json_review=[dict(path=SUP,sha256=digest(raw),inspection="JSON_CLOCK_FIELDS_OBSERVED_ONLY")],legacy_clock_review=[])).encode()
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/SUP;p.parent.mkdir(parents=True);p.write_bytes(raw)
            d=run(inv,clocks,Path(tmp))
        self.assertEqual(d["verified_metadata_count"],1)
        self.assertEqual(d["formal_inventory_review_count"],1)
        self.assertFalse(d["global_boundary_certified"])

if __name__=="__main__":unittest.main()
