import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from ciclo_reanudable_protegido_offline_v2 import GuardedSyntheticCycle

class GuardedCycleTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.j.begin(0,self.at(0))
        self.j.fail(0,"INTERRUPTED_UNVERIFIED")
        self.now=self.at(1)
        self.usage=lambda root:SimpleNamespace(free=100*1024**3)

    def at(self,i):
        return (self.plan.start+900*i+2)*10**9

    def cycle(self):
        return GuardedSyntheticCycle(self.root,self.plan,now=lambda:self.now,lock_path=self.lock)

    def producer(self,path,budget):
        for lock in (self.lock,self.lock.with_name(".intravela_v2.supervisor.lock"),
                     self.root.with_name(self.root.name+".coordinator.lock")):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                with CaptureLock(lock):
                    pass
        i=int(path.name.split("_")[1])
        p=path/f"supervisor_{i:032x}"
        p.mkdir()
        (p/"sample").write_bytes(b"synthetic")
        return dict(status="ACCEPTED")

    def evidence(self,i,s,t):
        return dict(first_receive_ns=self.at(i),last_receive_ns=self.at(i),records=10,
                    manifest_sha256=f"{i+1:064x}",session=f"pilot_{i:032x}",
                    supervisor=s,stored_bytes=100)

    def prepare(self,engine):
        self.now=self.at(2)
        engine.record_elapsed_missed()

    def test_complete_after_handoff(self):
        with patch.object(EvidenceRegistry,"_verified",autospec=True,
                          side_effect=lambda reg,i,s,t:self.evidence(i,s,t)):
            with self.cycle() as engine:
                self.prepare(engine)
                r=engine.step(usage=self.usage,synthetic_supervisor=self.producer)
                self.assertEqual(r["complete_blocks"],1)
                self.assertIsNotNone(engine.pilot_stack)
                self.now=self.at(3)
                engine.step(usage=self.usage,synthetic_supervisor=self.producer)
                self.now=self.at(4)
                r=engine.finalize()
            self.assertEqual(r["status"],"OFFLINE_SPARSE_FINAL_VERIFIED")
            self.assertEqual((r["complete_blocks"],r["failed_blocks"],r["missed_blocks"]),(2,1,1))
            self.assertFalse(r["authorizes_collection"])
            self.assertTrue(r["evaluation_sealed"])

    def test_failed_reacquisition_leaves_running(self):
        with self.cycle() as engine:
            self.prepare(engine)
            with patch.object(engine,"_acquire_pilot",side_effect=RuntimeError("CAPTURE_LOCK_UNAVAILABLE")):
                with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                    engine.step(usage=self.usage,synthetic_supervisor=self.producer)
            self.assertIsNone(engine.pilot_stack)
            self.assertTrue(engine.closed)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"RUNNING")
        self.assertTrue((self.root/"block_0002"/"supervisor_00000000000000000000000000000002"/"sample").exists())

    def test_rejected_producer_marks_failed_under_lock(self):
        with self.cycle() as engine:
            self.prepare(engine)
            with self.assertRaisesRegex(ValueError,"SUPERVISOR_REJECTED"):
                engine.step(usage=self.usage,synthetic_supervisor=lambda p,b:dict(status="REJECTED"))
            self.assertIsNotNone(engine.pilot_stack)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"FAILED")

    def test_interrupt_preserves_running_and_releases_locks(self):
        def interrupted(path,budget):
            (path/"partial").write_bytes(b"partial")
            raise KeyboardInterrupt()
        with self.cycle() as engine:
            self.prepare(engine)
            with self.assertRaises(KeyboardInterrupt):
                engine.step(usage=self.usage,synthetic_supervisor=interrupted)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"RUNNING")
        self.assertEqual((self.root/"block_0002"/"partial").read_bytes(),b"partial")
        with CaptureLock(self.lock):
            pass

if __name__=="__main__":
    unittest.main()
