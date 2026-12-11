import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from heartbeat_diagnostico_v2 import Heartbeat
from benchmark_reconciliacion_v2 import snapshot
import inspeccionar_abandono_v2 as inspector

class AbandonmentTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.root=self.base/"dataset"
        self.lock=self.base/"pilot.lock"
        p=patch.object(inspector,"DEFAULT_LOCK",self.lock)
        p.start()
        self.addCleanup(p.stop)
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.now=(self.plan.start+20)*10**9
        self.journal=Journal(self.root,self.plan)
        self.heartbeat=self.root.with_name(self.root.name+".heartbeat.json")

    def inspect(self):
        before=snapshot(self.root)
        result=inspector.inspect(self.root,now_ns=self.now)
        self.assertEqual(before,snapshot(self.root))
        for key in ("authorizes_collection","authorizes_recovery","authorizes_trades",
                    "authorizes_learning","coverage_certified"):
            self.assertIs(result[key],False)
        self.assertIs(result["evaluation_sealed"],True)
        return result

    def test_running_requires_review_even_with_recent_heartbeat(self):
        self.journal.begin(0,self.now)
        Heartbeat(self.heartbeat,clock=lambda:self.now).pulse("CAPTURE",index=0)
        r=self.inspect()
        self.assertEqual(r["status"],"UNRESOLVED_RUNNING_REVIEW_REQUIRED")
        self.assertEqual(r["heartbeat"]["age_seconds"],0)
        self.assertTrue(r["locks_acquired"])

    def test_expired_running_without_heartbeat(self):
        self.journal.begin(0,self.now)
        self.now=self.plan.end*10**9
        r=self.inspect()
        self.assertEqual(r["horizon_position"],"AFTER")
        self.assertEqual(r["status"],"UNRESOLVED_RUNNING_REVIEW_REQUIRED")
        self.assertEqual(r["heartbeat"]["status"],"ABSENT")

    def test_failed_block_is_not_recovered_automatically(self):
        self.journal.begin(0,self.now)
        self.journal.fail(0,"INTERRUPTED_UNVERIFIED")
        r=self.inspect()
        self.assertEqual(r["status"],"FAILED_REVIEW_REQUIRED")
        self.assertEqual(r["last_state"],"FAILED")

    def test_empty_journal(self):
        r=self.inspect()
        self.assertEqual(r["status"],"NO_RUNNING_BLOCK")
        self.assertIsNone(r["last_state"])

    def test_each_held_lock_prevents_intervention(self):
        paths=(self.lock.with_name(".intravela_v2.supervisor.lock"),
               self.lock,self.root.with_name(self.root.name+".coordinator.lock"))
        for path in paths:
            with self.subTest(path=path), CaptureLock(path):
                r=self.inspect()
                self.assertEqual(r["status"],"LOCK_UNAVAILABLE_NO_INTERVENTION")
                self.assertEqual(r["lock"],path.name)

    def test_invalid_heartbeat_informational_only(self):
        self.heartbeat.write_text("{broken",encoding="utf-8")
        r=self.inspect()
        self.assertEqual(r["heartbeat"]["status"],"INVALID_INFORMATIONAL_TELEMETRY")
        self.assertEqual(r["status"],"NO_RUNNING_BLOCK")

    def test_future_heartbeat_never_grants_authority(self):
        Heartbeat(self.heartbeat,clock=lambda:self.now+10**9).pulse("WAITING")
        r=self.inspect()
        self.assertEqual(r["heartbeat"]["age_seconds"],-1)
        self.assertEqual(r["status"],"NO_RUNNING_BLOCK")

    def test_missing_journal_never_created(self):
        self.journal.path.unlink()
        with self.assertRaisesRegex(ValueError,"EXISTING_JOURNAL_REQUIRED"):
            inspector.inspect(self.root,now_ns=self.now)
        self.assertFalse(self.journal.path.exists())

    def test_unresolved_journal_temp_stops_inspection(self):
        self.journal.path.with_suffix(".tmp").write_text("pending")
        with self.assertRaisesRegex(RuntimeError,"UNRESOLVED_JOURNAL_TEMP"):
            inspector.inspect(self.root,now_ns=self.now)

    def test_completed_evidence_mismatch_propagates(self):
        self.journal.begin(0,self.now)
        self.journal.complete(0,dict(first_receive_ns=self.now,last_receive_ns=self.now,
                                     records=1,manifest_sha256="a"*64))
        before=snapshot(self.root)
        with patch.object(inspector.EvidenceRegistry,"_reconcile",
                          side_effect=ValueError("PERSISTED_EVIDENCE_MISMATCH")):
            with self.assertRaisesRegex(ValueError,"PERSISTED_EVIDENCE_MISMATCH"):
                inspector.inspect(self.root,now_ns=self.now)
        self.assertEqual(before,snapshot(self.root))

if __name__=="__main__":
    unittest.main()
