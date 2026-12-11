import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from ciclo_incremental_experimental_v2 import ExperimentalCycle
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal

class CycleTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.cycle=ExperimentalCycle(self.root,self.plan)
        self.index=0
        self.clock=(self.plan.start+2)*10**9
        self.verified=[]
        def verify(i,s,t):
            self.verified.append(i)
            begin,_=self.plan.bounds(i)
            return dict(session=f"pilot_{i:032x}",supervisor=s,
                        manifest_sha256=f"{i:064x}",records=10,stored_bytes=100,
                        first_receive_ns=(begin+3)*10**9,last_receive_ns=(begin+4)*10**9)
        p=patch.object(self.cycle.registry,"_verified",side_effect=verify)
        p.start()
        self.addCleanup(p.stop)

    def produce(self,block,budget):
        dest=block/f"supervisor_{self.index:032x}"
        dest.mkdir(parents=True)
        (dest/"sample").write_bytes(b"evidence")
        self.clock+=800*10**9
        return {"status":"ACCEPTED"}

    def step(self,producer=None,free=20*1024**3):
        return self.cycle.step(now=lambda:self.clock,
            usage=lambda _:SimpleNamespace(free=free),
            synthetic_supervisor=producer or self.produce)

    def next(self):
        self.index+=1
        self.clock=(self.plan.start+self.index*900+2)*10**9

    def test_complete_four_blocks_and_final_audit(self):
        for i in range(4):
            r=self.step()
            self.assertEqual(r["status"],"EXPERIMENTAL_CYCLE_RECORDED")
            self.assertEqual(r["summary"]["verified_blocks"],i+1)
            self.assertFalse(r["authorizes_collection"])
            self.next()
        self.assertEqual(self.verified,[0,1,2,3])
        r=self.cycle.finalize(self.clock)
        self.assertEqual(r["status"],"EXPERIMENTAL_FINAL_VERIFIED")
        self.assertEqual(r["summary"]["records"],40)
        self.assertEqual(self.verified,[0,1,2,3,0,1,2,3])
        self.assertTrue(r["evaluation_sealed"])
        self.assertTrue(all(b["state"]=="COMPLETE" for b in Journal(self.root,self.plan).data["blocks"]))

    def test_missed_block(self):
        self.next()
        with self.assertRaisesRegex(ValueError,"CONSECUTIVE_BLOCK_REQUIRED"):
            self.step()
        self.assertTrue(self.cycle.closed)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"],[])

    def test_disk_reserve(self):
        with self.assertRaisesRegex(RuntimeError,"FREE_DISK_RESERVE"):
            self.step(free=0)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"],[])

    def test_recent_mutation_before_admission(self):
        self.step()
        self.next()
        (self.root/"block_0000"/("supervisor_"+32*"0")/"sample").write_bytes(b"changed!")
        with self.assertRaisesRegex(ValueError,"SNAPSHOT_CHANGED"):
            self.step()
        self.assertEqual(len(Journal(self.root,self.plan).data["blocks"]),1)

    def test_mutation_during_producer(self):
        self.step()
        self.next()
        def mutate(block,budget):
            result=self.produce(block,budget)
            (self.root/"block_0000"/("supervisor_"+32*"0")/"sample").write_bytes(b"changed!")
            return result
        with self.assertRaisesRegex(ValueError,"SNAPSHOT_CHANGED"):
            self.step(mutate)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"FAILED")

    def test_rejected_producer(self):
        with self.assertRaisesRegex(ValueError,"SUPERVISOR_REJECTED"):
            self.step(lambda b,t:{"status":"REJECTED"})
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"FAILED")
        with self.assertRaisesRegex(RuntimeError,"CYCLE_CLOSED"):
            self.step()

    def test_interrupt_preserves_running(self):
        def interrupt(b,t):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.step(interrupt)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"RUNNING")
        self.assertTrue(self.cycle.closed)

    def test_restart_refuses_implicit_resume(self):
        self.step()
        self.next()
        self.cycle=ExperimentalCycle(self.root,self.plan)
        with self.assertRaisesRegex(ValueError,"CONSECUTIVE_BLOCK_REQUIRED"):
            self.step()

if __name__=="__main__":
    unittest.main()
