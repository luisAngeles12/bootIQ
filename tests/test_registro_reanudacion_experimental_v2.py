import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from registro_captura_desarrollo_v2 import Journal
from plan_captura_desarrollo_v2 import Plan
from registro_reanudacion_experimental_v2 import restart_plan

class RestartTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.plan=Plan(start=1796860800,end=1796868000,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.registry=Mock()
        self.registry.root=self.root.resolve()
        self.registry.plan=self.plan
        self.registry._reconcile.return_value=[]

    def at(self,index,offset=2):
        return (self.plan.start+900*index+offset)*10**9

    def proposal(self,now):
        before=self.j.path.read_bytes()
        r=restart_plan(self.j,self.registry,now)
        self.assertEqual(self.j.path.read_bytes(),before)
        for key in ("authorizes_collection","authorizes_recovery","authorizes_trades",
                    "authorizes_learning","coverage_certified"):
            self.assertIs(r[key],False)
        self.assertIs(r["evaluation_sealed"],True)
        return r

    def test_interrupted_and_missed(self):
        self.j.begin(0,self.at(0))
        r=self.proposal(self.at(3))
        self.assertEqual([b["state"] for b in r["proposed_blocks"]],
                         ["FAILED","MISSED","MISSED"])
        self.assertEqual(r["next_future_index"],4)
        self.assertEqual(r["next_future_start"],self.plan.bounds(4)[0])
        self.assertEqual(self.j.data["blocks"][0]["state"],"RUNNING")

    def test_running_current_refused(self):
        self.j.begin(0,self.at(0))
        with self.assertRaisesRegex(ValueError,"RUNNING_INTERVAL_NOT_ELAPSED"):
            self.proposal(self.at(0,50))

    def test_failed_preserved(self):
        self.j.begin(0,self.at(0))
        self.j.fail(0,"INTERRUPTED_UNVERIFIED")
        r=self.proposal(self.at(2))
        self.assertEqual(r["proposed_blocks"][0],self.j.data["blocks"][0])
        self.assertEqual(r["transitions"],[{"index":1,"state":"MISSED"}])

    def test_expired_horizon(self):
        r=self.proposal(self.plan.end*10**9)
        self.assertEqual(len(r["proposed_blocks"]),self.plan.count)
        self.assertTrue(all(b["state"]=="MISSED" for b in r["proposed_blocks"]))
        self.assertIsNone(r["next_future_index"])
        self.assertIsNone(r["next_future_start"])

    def test_before_horizon(self):
        r=self.proposal(self.plan.start*10**9-1)
        self.assertEqual(r["next_future_index"],0)
        self.assertEqual(r["transitions"],[])

    def test_last_interval_no_future(self):
        r=self.proposal(self.at(self.plan.count-1))
        self.assertIsNone(r["next_future_index"])
        self.assertEqual(len(r["proposed_blocks"]),self.plan.count-1)

    def test_untracked_block_refused(self):
        (self.root/"block_0000").mkdir()
        with self.assertRaisesRegex(ValueError,"UNTRACKED_BLOCK"):
            self.proposal(self.at(2))

    def test_reconciliation_failure(self):
        self.registry._reconcile.side_effect=ValueError("PERSISTED_EVIDENCE_MISMATCH")
        with self.assertRaisesRegex(ValueError,"PERSISTED_EVIDENCE_MISMATCH"):
            self.proposal(self.at(2))

    def test_mismatched_registry(self):
        self.registry.root=self.root.parent
        with self.assertRaisesRegex(ValueError,"JOURNAL_REGISTRY_MISMATCH"):
            self.proposal(self.at(2))

    def test_complete_immutable(self):
        now=self.at(0)
        self.j.begin(0,now)
        evidence=dict(first_receive_ns=now,last_receive_ns=now,records=1,
                      manifest_sha256="a"*64,session="pilot_test",stored_bytes=100)
        self.j.complete(0,evidence)
        self.registry._reconcile.return_value=[(0,evidence)]
        r=self.proposal(self.at(2))
        self.assertEqual(r["proposed_blocks"][0],self.j.data["blocks"][0])
        self.assertEqual(r["verified"]["records"],1)

if __name__=="__main__":
    unittest.main()
