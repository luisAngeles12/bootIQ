import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from benchmark_reconciliacion_v2 import snapshot
import coordinador_reanudable_experimental_v2 as c

class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        p=patch.object(c,"DEFAULT_LOCK",self.lock)
        p.start()
        self.addCleanup(p.stop)
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.now=self.at(2)
        self.j.begin(0,self.at(0))
        self.j.fail(0,"INTERRUPTED_UNVERIFIED")
        path=self.root/"block_0000"
        path.mkdir()
        (path/"sample.part").write_bytes(b"partial")

    def at(self,i):
        return (self.plan.start+900*i+2)*10**9

    def coordinator(self):
        return c.ResumableCoordinator(self.root,self.plan,now=lambda:self.now)

    def test_restart_and_finalize(self):
        with self.coordinator() as engine:
            self.assertEqual(engine.status()["next_future_index"],3)
            r=engine.record_elapsed_missed()
            self.assertEqual(r["missed_blocks"],1)
        self.now=self.at(4)
        with self.coordinator() as engine:
            for _ in range(2):
                engine.record_elapsed_missed()
            r=engine.finalize()
            self.assertEqual(r["status"],"OFFLINE_SPARSE_FINAL_VERIFIED")
            self.assertEqual((r["complete_blocks"],r["failed_blocks"],r["missed_blocks"]),(0,1,3))
            self.assertFalse(r["authorizes_collection"])
            self.assertFalse(r["coverage_certified"])
            self.assertTrue(r["evaluation_sealed"])
        self.assertEqual((self.root/"block_0000"/"sample.part").read_bytes(),b"partial")
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][0]["state"],"FAILED")

    def test_all_locks_held_inside_context(self):
        with self.coordinator():
            for path in (self.lock,self.lock.with_name(".intravela_v2.supervisor.lock"),
                         self.root.with_name(self.root.name+".coordinator.lock")):
                with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                    with CaptureLock(path):
                        pass
        with CaptureLock(self.lock):
            pass

    def test_active_lock_refused(self):
        before=snapshot(self.root)
        with CaptureLock(self.lock):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                with self.coordinator():
                    pass
        self.assertEqual(before,snapshot(self.root))

    def test_current_interval_not_missed(self):
        self.now=self.at(1)
        with self.coordinator() as engine:
            with self.assertRaisesRegex(ValueError,"BLOCK_NOT_ELAPSED"):
                engine.record_elapsed_missed()
        self.assertEqual(len(Journal(self.root,self.plan).data["blocks"]),1)

    def test_mutation_prevents_append(self):
        with self.coordinator() as engine:
            (self.root/"block_0000"/"sample.part").write_bytes(b"altered")
            with self.assertRaises(ValueError):
                engine.record_elapsed_missed()
        self.assertEqual(len(Journal(self.root,self.plan).data["blocks"]),1)

    def test_interrupt_after_commit_reconstructs(self):
        original=Journal._commit
        def interrupt(j,blocks):
            original(j,blocks)
            raise KeyboardInterrupt()
        with self.coordinator() as engine:
            with patch.object(Journal,"_commit",interrupt):
                with self.assertRaises(KeyboardInterrupt):
                    engine.record_elapsed_missed()
        with self.coordinator() as engine:
            self.assertEqual(engine.status()["recorded_blocks"],2)
            self.assertEqual(engine.verifier.blocks[1]["state"],"MISSED")

    def test_running_refused(self):
        b=dict(index=1,bounds=list(self.plan.bounds(1)),state="RUNNING",reason="STARTED")
        self.j._commit(self.j.data["blocks"]+[b])
        with self.assertRaisesRegex(ValueError,"UNRESOLVED_RUNNING_BLOCK"):
            with self.coordinator():
                pass

    def test_missing_journal_not_created(self):
        self.j.path.unlink()
        with self.assertRaisesRegex(ValueError,"EXISTING_JOURNAL_REQUIRED"):
            with self.coordinator():
                pass
        self.assertFalse(self.j.path.exists())

if __name__=="__main__":
    unittest.main()
