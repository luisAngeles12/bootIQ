import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from recoger_reversion_programada_v1 import collect,command
from validar_reversion_prospectiva_v1 import CAPTURE_SECONDS,CAPTURE_TIMEOUT,MIN_SPAN_SECONDS,DAYS,slots

class Clock:
    def __init__(self,t):self.t=t
    def now(self):return self.t
    def sleep(self,n):self.t+=n

def spec():
    return dict(slots=slots("2027-01-01",14)[:2],prior_manifest_sha256=[],prior_max_timestamp_ns=1)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/"schedule"
        self.p=spec();self.clock=Clock(self.p["slots"][0]["start"])
        self.calls=[]
    def tearDown(self):self.tmp.cleanup()
    def runner(self,args,**kwargs):
        self.calls.append(args)
        self.assertEqual(args[args.index("--seconds")+1],str(CAPTURE_SECONDS))
        self.assertEqual(args[args.index("--attempts")+1],"1")
        self.clock.t+=CAPTURE_SECONDS
        return SimpleNamespace(returncode=0)
    def admit(self,dest):
        path=dest/"pilot_test";path.mkdir()
        return path,("a" if dest.name.endswith("01") else "b")*64
    def check(self,slot,path,sha,prior,used):
        self.assertTrue(path.exists())
        self.assertNotIn(sha,used)
        return "pilot_"+slot["day"]
    def run_collect(self,**kwargs):
        return collect(self.p,"p"*64,self.root,clock=self.clock.now,sleep=self.clock.sleep,
                       runner=kwargs.pop("runner",self.runner),admit=self.admit,check=self.check,**kwargs)
    def test_duration_compatible_with_existing_cap(self):
        self.assertEqual(CAPTURE_SECONDS,14400)
        self.assertLess(MIN_SPAN_SECONDS,CAPTURE_SECONDS)
        self.assertGreaterEqual(DAYS*CAPTURE_SECONDS,100*3600)
        self.assertIn("--deep-context",command(self.root))
    def test_no_manual_restart_required_and_no_repeated_slots(self):
        r=self.run_collect()
        self.assertEqual(len(self.calls),2)
        self.assertTrue(all(x["status"]=="ACCEPTED" for x in r["slots"].values()))
        self.assertEqual(len(json.loads((self.root/"ledger.json").read_text())),2)
        self.run_collect()
        self.assertEqual(len(self.calls),2)
    def test_once_resumes_next_slot(self):
        self.run_collect(once=True)
        self.assertEqual(len(self.calls),1)
        self.run_collect(once=True)
        self.assertEqual(len(self.calls),1)
        self.clock.t=self.p["slots"][1]["start"]
        self.run_collect(once=True)
        self.assertEqual(len(self.calls),2)
    def test_future_slot_does_not_launch_once(self):
        self.clock.t-=100
        self.run_collect(once=True)
        self.assertEqual(self.calls,[])
    def test_missed_slot_blocks_all_later_slots(self):
        self.clock.t+=601
        r=self.run_collect()
        self.assertEqual(list(r["slots"].values())[0]["status"],"MISSED")
        self.clock.t=self.p["slots"][1]["start"]
        self.run_collect()
        self.assertEqual(self.calls,[])
    def test_nonzero_or_timeout_never_retry(self):
        def fail(*a,**k):self.calls.append(a);raise subprocess.TimeoutExpired("pilot",1)
        r=self.run_collect(runner=fail)
        self.assertEqual(list(r["slots"].values())[0]["status"],"FAILED")
        self.run_collect()
        self.assertEqual(len(self.calls),1)
        self.assertEqual(json.loads((self.root/"ledger.json").read_text()),[])
    def test_crash_after_intent_never_restarts_slot(self):
        def crash(*a,**k):self.calls.append(a);raise SystemExit(7)
        with self.assertRaises(SystemExit):self.run_collect(runner=crash)
        r=self.run_collect()
        self.assertEqual(list(r["slots"].values())[0]["status"],"INTERRUPTED_UNVERIFIED")
        self.assertEqual(len(self.calls),1)
    def test_plan_changes_before_launch_block_collection(self):
        def check_code():raise ValueError("PLAN_OR_CODE_CHANGED")
        with self.assertRaisesRegex(ValueError,"PLAN_OR_CODE_CHANGED"):
            self.run_collect(verify_frozen=check_code)
        self.assertEqual(len(self.calls),0)

    def test_all_25_slots_simulated_once_each(self):
        self.p["slots"]=slots("2027-01-01",14)
        def admit(dest):
            path=dest/"pilot_test";path.mkdir()
            return path,__import__("hashlib").sha256(dest.name.encode()).hexdigest()
        r=collect(self.p,"p"*64,self.root,clock=self.clock.now,sleep=self.clock.sleep,
                  runner=self.runner,admit=admit,check=self.check)
        self.assertEqual(len(self.calls),DAYS)
        self.assertEqual(len(json.loads((self.root/"ledger.json").read_text())),DAYS)
        self.assertTrue(all(x["status"]=="ACCEPTED" for x in r["slots"].values()))
