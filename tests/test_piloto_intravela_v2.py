import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from almacenar_intravela_v2 import SegmentWriter
from esquema_intravela_v2 import normalize,SIZES
from piloto_intravela_v2 import audit,run,ACTIVOS
from recursos_disco_intravela_v2 import DiskBudget

T=1796800000000000000

def dataset(root,session="s",*,assets=ACTIVOS,sizes=SIZES,clock=True):
    w=SegmentWriter(root,session)
    seq=0
    ids={str(i+1):a for i,a in enumerate(ACTIVOS)}
    for i,a in enumerate(ACTIVOS):
        if a not in assets:
            continue
        seq+=1
        raw=json.dumps({"name":"candles-generated","msg":{"active_id":i+1,
            "at":T,"bid":1.1,"ask":1.2,"value":1.15,
            "candles":{str(s):{"from":1796800000} for s in sizes}}})
        w.append(normalize(raw,ids=ids,receive_ns=T,monotonic_ns=seq,
                           session=session,sequence=seq))
    if clock:
        seq+=1
        w.append(normalize(json.dumps({"name":"timeSync","msg":T//10**6}),
                 ids=ids,receive_ns=T,monotonic_ns=seq,session=session,sequence=seq))
    return w.finish(complete=True)

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def test_accepted(self):
        dataset(self.root)
        r=audit(self.root/"s",100,100)
        self.assertEqual(r["status"],"PILOT_ACCEPTED")
        self.assertEqual(r["records"],6)
        self.assertEqual(r["timesync"],1)
        self.assertEqual(r["units"],{"ns":5,"ms":1})
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        startup=r["startup_diagnostic"]
        self.assertEqual(startup["records"],6)
        self.assertIsNone(startup["first_stability_observation"])
        self.assertNotIn("blocks",startup)
        self.assertFalse(startup["authorizes_trades"])
        self.assertTrue(startup["evaluation_sealed"])

    def test_balance_mismatch(self):
        dataset(self.root)
        self.assertIn("BALANCE_MISMATCH",audit(self.root/"s",100,99)["reasons"])

    def test_invalid_balance(self):
        dataset(self.root)
        self.assertIn("BALANCE_MISMATCH",audit(self.root/"s",True,True)["reasons"])

    def test_missing_asset(self):
        dataset(self.root,assets=ACTIVOS[:-1])
        self.assertIn("MISSING_COVERAGE:"+ACTIVOS[-1],audit(self.root/"s",100,100)["reasons"])

    def test_missing_size(self):
        dataset(self.root,sizes=(60,))
        r=audit(self.root/"s",100,100)
        self.assertEqual(r["status"],"PILOT_REJECTED")
        self.assertEqual(len(r["reasons"]),5)

    def test_missing_clock(self):
        dataset(self.root,clock=False)
        self.assertIn("NO_TIMESYNC",audit(self.root/"s",100,100)["reasons"])

    def test_clock_only(self):
        dataset(self.root,assets=())
        self.assertEqual(len(audit(self.root/"s",100,100)["reasons"]),5)

    def test_incomplete(self):
        w=SegmentWriter(self.root,"s")
        w.finish()
        with self.assertRaises(ValueError):
            audit(self.root/"s",100,100)

    def fake(self,mode="PRACTICE"):
        return SimpleNamespace(get_balance_mode=lambda:mode,get_balance=lambda:100,
                               check_connect=lambda:True)

    def test_real_blocked(self):
        with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
            run(self.fake("REAL"),self.root,10)
        self.assertEqual(list(self.root.iterdir()),[])

    def test_lock(self):
        (self.root/".pilot.lock").touch()
        with self.assertRaises(FileExistsError):
            run(self.fake(),self.root,10)
        self.assertTrue((self.root/".pilot.lock").exists())

    def test_failure_report(self):
        with patch("piloto_intravela_v2.capture",side_effect=RuntimeError("failure")):
            with self.assertRaises(RuntimeError):
                run(self.fake(),self.root,10)
        files=list(self.root.glob("*_audit.json"))
        self.assertEqual(len(files),1)
        self.assertEqual(json.loads(files[0].read_text())["status"],"PILOT_FAILED")
        self.assertFalse((self.root/".pilot.lock").exists())

    def test_bootstrap_balance_no_redundant_query(self):
        iq=self.fake()
        calls=[]
        def balance():
            calls.append(1)
            return 100
        iq.get_balance=balance
        def simulated(iq,root,session,seconds):
            self.assertEqual(calls,[])
            m=dataset(root,session)
            return dict(accepted=6,ignored=0,written=6,highwater=1,manifest=m)
        with patch("piloto_intravela_v2.capture",side_effect=simulated):
            r=run(iq,self.root,10,initial_balance=100)
        self.assertEqual(calls,[1])
        self.assertEqual(r["initial_balance_source"],"connection_bootstrap")
        self.assertEqual(r["status"],"PILOT_ACCEPTED")

    def test_disconnected_before_capture(self):
        iq=self.fake()
        iq.check_connect=lambda:False
        with patch("piloto_intravela_v2.capture") as cap:
            with self.assertRaisesRegex(RuntimeError,"SESSION_LOST_BEFORE_CAPTURE"):
                run(iq,self.root,10,initial_balance=100)
            cap.assert_not_called()

    def test_final_balance_timeout_preserves_audit(self):
        iq=self.fake()
        def timeout():
            raise TimeoutError("balance")
        iq.get_balance=timeout
        def simulated(iq,root,session,seconds):
            m=dataset(root,session)
            return dict(accepted=6,ignored=0,written=6,highwater=1,manifest=m)
        with patch("piloto_intravela_v2.capture",side_effect=simulated):
            r=run(iq,self.root,10,initial_balance=100)
        self.assertEqual(r["status"],"PILOT_REJECTED")
        self.assertEqual(r["reasons"],["BALANCE_UNVERIFIED"])
        self.assertEqual(r["balance_final_error"],"TimeoutError")
        self.assertIsNone(r["balance_final"])
        self.assertEqual(r["records"],6)
        self.assertEqual(json.loads((self.root/(r["session"]+"_audit.json")).read_text()),r)

    def test_success_report(self):
        def simulated(iq,root,session,seconds):
            m=dataset(root,session)
            return dict(accepted=6,ignored=0,written=6,highwater=1,manifest=m)
        with patch("piloto_intravela_v2.capture",side_effect=simulated):
            r=run(self.fake(),self.root,10)
        self.assertEqual(r["status"],"PILOT_ACCEPTED")
        self.assertEqual(json.loads((self.root/(r["session"]+"_audit.json")).read_text()),r)
        self.assertFalse((self.root/".pilot.lock").exists())

    def test_deep_context_passed_to_capture(self):
        budget=DiskBudget()
        def simulated(iq,root,session,seconds,**kwargs):
            self.assertEqual(seconds,14400)
            self.assertEqual(kwargs,dict(extended=True,deep_context=True,
                                         compression_level=6,disk_budget=budget))
            m=dataset(root,session)
            return dict(accepted=6,ignored=0,written=6,highwater=1,manifest=m)
        with patch("piloto_intravela_v2.capture",side_effect=simulated):
            r=run(self.fake(),self.root,14400,extended=True,deep_context=True,
                  compression_level=6,disk_budget=budget)
        self.assertEqual(r["status"],"PILOT_ACCEPTED")
        self.assertEqual(r["requested_seconds"],14400)
        self.assertIs(r["deep_context"],True)
        self.assertIs(r["authorizes_trades"],False)
        self.assertIs(r["authorizes_learning"],False)

if __name__=="__main__":
    unittest.main()

