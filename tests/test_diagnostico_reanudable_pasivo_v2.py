import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import ExitStack
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from heartbeat_diagnostico_v2 import Heartbeat
from inspeccionar_abandono_v2 import read_heartbeat
import diagnostico_reanudable_pasivo_v2 as d
import persistir_reanudacion_experimental_v2 as recovery
import ciclo_reanudable_pasivo_v2 as passive

class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.now=(self.plan.start-30)*10**9
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.config=SimpleNamespace(MODO_CUENTA="PRACTICE")
        self.stack.enter_context(patch.dict(sys.modules,{"config":self.config}))
        self.stack.enter_context(patch.object(d,"DEFAULT_LOCK",self.lock))
        self.stack.enter_context(patch.object(recovery,"DEFAULT_LOCK",self.lock))
        self.stack.enter_context(patch.object(d.time,"time_ns",lambda:self.now))
        self.stack.enter_context(patch.object(d.time,"sleep",side_effect=self.sleep))
        original=passive.PassiveResumeCycle
        def cycle(root,plan,**kwargs):
            engine=original(root,plan,**kwargs)
            engine.lock_path=self.lock
            return engine
        self.stack.enter_context(patch.object(d,"PassiveResumeCycle",side_effect=cycle))
        self.launch=self.stack.enter_context(patch.object(passive,"supervise",side_effect=AssertionError("NO_BROKER_IN_TEST")))

    def sleep(self,seconds):
        self.now+=round(seconds*10**9)

    def test_expired_recovery_reconciles_without_capture(self):
        j=Journal(self.root,self.plan)
        j.begin(0,self.plan.start*10**9)
        self.now=self.plan.end*10**9
        digest=hashlib.sha256(j.path.read_bytes()).hexdigest()
        r=d.diagnostic(self.root,resume_sha256=digest)
        self.assertEqual(r["status"],"PASSIVE_RESUME_DIAGNOSTIC_PARTIAL_RECONCILED")
        self.assertFalse(r["all_blocks_completed"])
        self.assertEqual(r["failed_blocks"],1)
        self.assertEqual(r["missed_blocks"],3)
        self.assertEqual(r["new_blocks"],[])
        self.assertEqual(r["recovery"]["status"],"OFFLINE_UNIFIED_RECOVERY_ONLY")
        self.assertEqual(Journal(self.root,self.plan).plan,self.plan)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertFalse(r["coverage_certified"])
        self.assertTrue(r["evaluation_sealed"])
        self.launch.assert_not_called()

    def test_wrong_digest_no_mutation(self):
        j=Journal(self.root,self.plan)
        before=j.path.read_bytes()
        self.now=self.plan.end*10**9
        with self.assertRaisesRegex(ValueError,"PROGRESS_DIGEST_MISMATCH"):
            d.diagnostic(self.root,resume_sha256="0"*64)
        self.assertEqual(j.path.read_bytes(),before)
        self.launch.assert_not_called()

    def test_start_rejects_past_and_existing_root(self):
        self.now=self.plan.start*10**9
        with self.assertRaisesRegex(ValueError,"START_MUST_BE_NEXT_FUTURE_INTERVAL"):
            d.diagnostic(self.root,start=self.plan.start)
        self.assertFalse(self.root.exists())
        Journal(self.root,self.plan)
        self.now-=30*10**9
        with self.assertRaisesRegex(ValueError,"NEW_DIAGNOSTIC_ROOT_REQUIRED"):
            d.diagnostic(self.root,start=self.plan.start)
        self.launch.assert_not_called()

    def test_real_and_ambiguous_mode_rejected(self):
        with self.assertRaisesRegex(ValueError,"CHOOSE_START_OR_RESUME"):
            d.diagnostic(self.root)
        self.config.MODO_CUENTA="REAL"
        with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
            d.diagnostic(self.root,start=self.plan.start)
        self.assertFalse(self.root.exists())
        self.launch.assert_not_called()

    def test_historical_heartbeat_selection(self):
        legacy=self.root.with_name(self.root.name+".heartbeat.json")
        newer=self.root.with_name(self.root.name+".heartbeat."+"a"*32+".json")
        invalid=self.root.with_name(self.root.name+".heartbeat."+"b"*32+".json")
        Heartbeat(legacy,clock=lambda:self.now-10**9).pulse("STOPPED")
        Heartbeat(newer,clock=lambda:self.now).pulse("WAITING",index=2)
        invalid.write_text("broken",encoding="utf-8")
        result=read_heartbeat(self.root,self.now)
        self.assertEqual(result["source"],newer.name)
        self.assertEqual(result["valid_files"],2)
        self.assertEqual(result["invalid_files"],1)
        self.assertEqual(result["phase"],"WAITING")

if __name__=="__main__":
    unittest.main()
