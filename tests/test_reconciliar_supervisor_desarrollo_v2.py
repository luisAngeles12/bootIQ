import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from plan_captura_desarrollo_v2 import Plan
from reconciliar_supervisor_desarrollo_v2 import reconcile_supervisor

class Tests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)/("supervisor_"+"a"*32)
        self.root.mkdir()
        self.dest = self.root/"attempt_01"
        self.dest.mkdir()
        self.session = "pilot_"+"b"*32
        (self.dest/self.session).mkdir()
        self.plan = Plan()
        self.ns = self.plan.start*10**9
        self.report = dict(status="ACCEPTED",authorizes_trades=False,
                           authorizes_learning=False,evaluation_sealed=True,
                           attempts=[dict(attempt=1,directory="attempt_01",
                                          started_ns=self.ns,ended_ns=self.ns+100*10**9,
                                          outcome="ACCEPTED",returncode=0)])
        self.evidence = dict(session=self.session,first_receive_ns=self.ns+1,
                             last_receive_ns=self.ns+90*10**9,records=2)
        self.audit = self.dest/(self.session+"_audit.json")
        self.audit.write_text(json.dumps(dict(session=self.session,status="PILOT_ACCEPTED")),
                              encoding="utf-8")
        self.save()

    def save(self):
        (self.root/"supervisor.json").write_text(json.dumps(self.report),encoding="utf-8")

    def run_check(self):
        with patch("reconciliar_supervisor_desarrollo_v2.inspect_session",return_value=self.evidence):
            return reconcile_supervisor(self.root,self.plan,0,self.ns+200*10**9)

    def test_accepted(self):
        self.assertEqual(self.run_check()["status"],"OFFLINE_VERIFIED")

    def test_bad_status(self):
        self.report["status"]="RUNNING"
        self.save()
        with self.assertRaisesRegex(ValueError,"SUPERVISOR_NOT_ACCEPTED"):
            self.run_check()

    def test_bad_directory(self):
        self.report["attempts"][0]["directory"]="../attempt_01"
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_ATTEMPT_DIRECTORY"):
            self.run_check()

    def test_outcome_mismatch(self):
        self.report["attempts"][0]["returncode"]=1
        self.save()
        with self.assertRaisesRegex(ValueError,"ATTEMPT_EVIDENCE_MISMATCH"):
            self.run_check()

    def test_untracked(self):
        (self.root/"unknown.txt").touch()
        with self.assertRaisesRegex(ValueError,"UNTRACKED_SUPERVISOR_FILES"):
            self.run_check()

    def test_outside_attempt(self):
        self.evidence["last_receive_ns"]=self.ns+101*10**9
        with self.assertRaisesRegex(ValueError,"RECEIPT_OUTSIDE_ATTEMPT"):
            self.run_check()

    def test_outside_block(self):
        self.report["attempts"][0]["started_ns"]=self.ns-1
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_ATTEMPT_ADMISSION"):
            self.run_check()

    def test_retry_history(self):
        first = self.report["attempts"][0]
        first.update(outcome="RETRY_CONNECTION_LOST",returncode=1)
        self.audit.write_text(json.dumps(dict(session=self.session,status="PILOT_FAILED")),
                              encoding="utf-8")
        (self.dest/(self.session+"_failure.json")).write_text(json.dumps(
            dict(session=self.session,status="CAPTURE_INTERRUPTED",reason="SESSION_LOST",
                 consumer_alive=False,accepted=2,ignored=0,written=2)),encoding="utf-8")
        second = self.root/"attempt_02"
        second.mkdir()
        session2 = "pilot_"+"c"*32
        (second/session2).mkdir()
        (second/(session2+"_audit.json")).write_text(json.dumps(
            dict(session=session2,status="PILOT_ACCEPTED")),encoding="utf-8")
        self.report["attempts"].append(dict(attempt=2,directory="attempt_02",
            started_ns=self.ns+105*10**9,ended_ns=self.ns+180*10**9,
            outcome="ACCEPTED",returncode=0))
        self.evidence.update(session=session2,first_receive_ns=self.ns+106*10**9,
                             last_receive_ns=self.ns+179*10**9)
        self.save()
        original = self.run_check()
        self.assertEqual(original["status"],"OFFLINE_VERIFIED")
        failure = self.dest/(self.session+"_failure.json")
        data = json.loads(failure.read_text(encoding="utf-8"))
        data["diagnostic_note"] = "modified after initial verification"
        failure.write_text(json.dumps(data),encoding="utf-8")
        modified = self.run_check()
        self.assertNotEqual(original["evidence"]["failed_attempts_sha256"],
                            modified["evidence"]["failed_attempts_sha256"])
        self.report["attempts"][1]["started_ns"]=self.ns+104*10**9
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_ATTEMPT_ADMISSION"):
            self.run_check()

if __name__ == "__main__":
    unittest.main()
