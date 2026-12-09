import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from supervisor_intravela_v2 import classify,supervise

def reports(root,reason="SESSION_LOST",accepted=False):
    session="pilot_test"
    a=dict(session=session,status="PILOT_ACCEPTED" if accepted else "PILOT_FAILED")
    (root/(session+"_audit.json")).write_text(json.dumps(a))
    if not accepted:
        f=dict(session=session,status="CAPTURE_INTERRUPTED",reason=reason,
               consumer_alive=False,accepted=3,ignored=1,written=2)
        (root/(session+"_failure.json")).write_text(json.dumps(f))

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)

    def test_retry_only_connection(self):
        reports(self.root)
        self.assertEqual(classify(self.root,1),"RETRY_CONNECTION_LOST")

    def test_stop_mode_loss(self):
        reports(self.root,"PRACTICE_MODE_LOST")
        self.assertEqual(classify(self.root,1),"STOP_UNVERIFIED")

    def test_stop_storage_failure(self):
        reports(self.root,"CONSUMER_OSError")
        self.assertEqual(classify(self.root,1),"STOP_UNVERIFIED")

    def test_lock(self):
        reports(self.root)
        (self.root/".pilot.lock").touch()
        self.assertEqual(classify(self.root,1),"STOP_LOCK_PRESENT")

    def test_unaccounted(self):
        reports(self.root)
        p=self.root/"pilot_test_failure.json"
        f=json.loads(p.read_text())
        f["written"]=1
        p.write_text(json.dumps(f))
        self.assertEqual(classify(self.root,1),"STOP_UNVERIFIED")

    def test_live_consumer(self):
        reports(self.root)
        p=self.root/"pilot_test_failure.json"
        f=json.loads(p.read_text())
        f["consumer_alive"]=True
        p.write_text(json.dumps(f))
        self.assertEqual(classify(self.root,1),"STOP_UNVERIFIED")

    def test_retry_success(self):
        dirs=[]
        sleeps=[]
        def runner(args,**kw):
            root=Path(args[args.index("--root")+1])
            dirs.append(root)
            success=len(dirs)==2
            reports(root,accepted=success)
            return SimpleNamespace(returncode=0 if success else 1)
        r=supervise(self.root,10,runner=runner,sleeper=sleeps.append)
        self.assertEqual(r["status"],"ACCEPTED")
        self.assertEqual(sleeps,[5])
        self.assertNotEqual(dirs[0],dirs[1])
        self.assertFalse(r["authorizes_trades"])

    def test_retry_limit(self):
        sleeps=[]
        def runner(args,**kw):
            reports(Path(args[args.index("--root")+1]))
            return SimpleNamespace(returncode=1)
        r=supervise(self.root,10,attempts=3,runner=runner,sleeper=sleeps.append)
        self.assertEqual(r["status"],"RETRY_LIMIT")
        self.assertEqual(sleeps,[5,10])

    def test_timeout(self):
        def runner(args,**kw):
            raise subprocess.TimeoutExpired(args,kw["timeout"])
        r=supervise(self.root,10,runner=runner,sleeper=lambda _:self.fail("unexpected retry"))
        self.assertEqual(r["status"],"STOP_TIMEOUT")

    def test_invalid_limits(self):
        for seconds,attempts in ((0,3),(10,0),(10,6),(True,3)):
            with self.assertRaises(ValueError):
                supervise(self.root,seconds,attempts=attempts)

    def test_total_timeout_caps_subprocess(self):
        timeouts=[]
        def runner(args,**kw):
            timeouts.append(kw["timeout"])
            reports(Path(args[args.index("--root")+1]),accepted=True)
            return SimpleNamespace(returncode=0)
        r=supervise(self.root,10,total_timeout=30,clock=lambda:0,runner=runner)
        self.assertEqual(r["status"],"ACCEPTED")
        self.assertEqual(timeouts,[30])

    def test_total_timeout_rejects_late_result(self):
        now=[0]
        def runner(args,**kw):
            reports(Path(args[args.index("--root")+1]),accepted=True)
            now[0]=30
            return SimpleNamespace(returncode=0)
        r=supervise(self.root,10,total_timeout=30,clock=lambda:now[0],runner=runner)
        self.assertEqual(r["status"],"STOP_TOTAL_TIMEOUT")

    def test_total_timeout_prevents_retry(self):
        now=[0]
        calls=[]
        def runner(args,**kw):
            calls.append(1)
            reports(Path(args[args.index("--root")+1]))
            now[0]=20
            return SimpleNamespace(returncode=1)
        r=supervise(self.root,10,total_timeout=30,clock=lambda:now[0],runner=runner,
                    sleeper=lambda _:self.fail("unexpected retry"))
        self.assertEqual(r["status"],"STOP_TOTAL_TIMEOUT")
        self.assertEqual(len(calls),1)

    def test_total_timeout_invalid(self):
        for value in (9,True,-1,1.5):
            with self.assertRaises(ValueError):
                supervise(self.root,10,total_timeout=value)
