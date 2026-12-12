import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
import coordinador_reanudable_experimental_v2 as coordinator
from ciclo_reanudable_experimental_v2 import ResumableSyntheticCycle

class ResumedCycleTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        p=patch.object(coordinator,"DEFAULT_LOCK",Path(tmp.name)/"pilot.lock")
        p.start()
        self.addCleanup(p.stop)
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.j.begin(0,self.at(0))
        self.j.fail(0,"INTERRUPTED_UNVERIFIED")
        self.now=self.at(1)
        self.called=0
        self.usage=lambda root:SimpleNamespace(free=100*1024**3)

    def at(self,i):
        return (self.plan.start+900*i+2)*10**9

    def cycle(self):
        return ResumableSyntheticCycle(self.root,self.plan,now=lambda:self.now)

    def producer(self,path,budget):
        self.called+=1
        index=int(path.name.split("_")[1])
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"RUNNING")
        p=path/f"supervisor_{index:032x}"
        p.mkdir(parents=True)
        (p/"synthetic.txt").write_bytes(b"synthetic evidence")
        return dict(status="ACCEPTED")

    def evidence(self,index,supervisor,stamp):
        return dict(first_receive_ns=self.at(index),last_receive_ns=self.at(index),
                    records=10,manifest_sha256=f"{index+1:064x}",
                    session=f"pilot_{index:032x}",supervisor=supervisor,stored_bytes=100)

    def test_resume_after_failed_and_missed(self):
        with patch.object(EvidenceRegistry,"_verified",autospec=True,
                          side_effect=lambda reg,i,s,t:self.evidence(i,s,t)):
            with self.cycle() as engine:
                self.assertEqual(engine.target,2)
                self.now=self.at(2)
                engine.record_elapsed_missed()
                r=engine.step(usage=self.usage,synthetic_supervisor=self.producer)
                self.assertEqual(r["status"],"OFFLINE_SYNTHETIC_RESUME_RECORDED")
                self.assertEqual(r["complete_blocks"],1)
                self.assertFalse(r["authorizes_collection"])
                self.now=self.at(3)
                engine.step(usage=self.usage,synthetic_supervisor=self.producer)
                self.now=self.at(4)
                result=engine.finalize()
            self.assertEqual(result["status"],"OFFLINE_SPARSE_FINAL_VERIFIED")
            self.assertEqual((result["complete_blocks"],result["failed_blocks"],result["missed_blocks"]),(2,1,1))
            self.assertEqual(result["summary"]["records"],20)

    def test_current_interval_excluded_at_restart(self):
        with self.cycle() as engine:
            with self.assertRaisesRegex(ValueError,"BOUND_FUTURE_INTERVAL_REQUIRED"):
                engine.step(usage=self.usage,synthetic_supervisor=self.producer)
        self.assertEqual(self.called,0)

    def test_expired_admission(self):
        with self.cycle() as engine:
            self.now=self.at(2)+21*10**9
            engine.record_elapsed_missed()
            with self.assertRaisesRegex(ValueError,"ADMISSION_WINDOW_EXPIRED"):
                engine.step(usage=self.usage,synthetic_supervisor=self.producer)
        self.assertEqual(self.called,0)

    def test_disk_reserve(self):
        with self.cycle() as engine:
            self.now=self.at(2)
            engine.record_elapsed_missed()
            with self.assertRaisesRegex(RuntimeError,"FREE_DISK_RESERVE"):
                engine.step(usage=lambda root:SimpleNamespace(free=0),synthetic_supervisor=self.producer)
        self.assertEqual(self.called,0)
        self.assertEqual(len(Journal(self.root,self.plan).data["blocks"]),2)

    def test_rejected_producer_preserves_failure(self):
        with self.cycle() as engine:
            self.now=self.at(2)
            engine.record_elapsed_missed()
            with self.assertRaisesRegex(ValueError,"SUPERVISOR_REJECTED"):
                engine.step(usage=self.usage,synthetic_supervisor=lambda p,b:dict(status="REJECTED"))
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"FAILED")

    def test_interrupt_preserves_running(self):
        def interrupt(path,budget):
            path.mkdir()
            (path/"partial").write_bytes(b"partial")
            raise KeyboardInterrupt()
        with self.cycle() as engine:
            self.now=self.at(2)
            engine.record_elapsed_missed()
            with self.assertRaises(KeyboardInterrupt):
                engine.step(usage=self.usage,synthetic_supervisor=interrupt)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"RUNNING")
        self.assertEqual((self.root/"block_0002"/"partial").read_bytes(),b"partial")
        with self.assertRaisesRegex(ValueError,"UNRESOLVED_RUNNING_BLOCK"):
            with self.cycle():
                pass

    def test_single_verification_and_independent_final(self):
        with patch.object(EvidenceRegistry,"_verified",autospec=True,
                          side_effect=lambda reg,i,s,t:self.evidence(i,s,t)) as check:
            with self.cycle() as engine:
                self.now=self.at(2)
                engine.record_elapsed_missed()
                engine.step(usage=self.usage,synthetic_supervisor=self.producer)
                self.assertEqual(check.call_count,1)
                self.now=self.at(4)
                engine.record_elapsed_missed()
                engine.finalize()
                self.assertEqual(check.call_count,2)

    def test_deadline_crossed_during_verification(self):
        def slow(reg,i,s,t):
            self.now=self.plan.bounds(i)[1]*10**9
            return self.evidence(i,s,t)
        with patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=slow):
            with self.cycle() as engine:
                self.now=self.at(2)
                engine.record_elapsed_missed()
                with self.assertRaisesRegex(ValueError,"TERMINAL_DEADLINE_EXPIRED"):
                    engine.step(usage=self.usage,synthetic_supervisor=self.producer)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"FAILED")
        self.assertTrue((self.root/"block_0002").exists())

    def test_terminal_clock_reversal(self):
        def reversed_clock(reg,i,s,t):
            self.now=self.at(i)-10**9
            return self.evidence(i,s,t)
        with patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=reversed_clock):
            with self.cycle() as engine:
                self.now=self.at(2)
                engine.record_elapsed_missed()
                with self.assertRaisesRegex(ValueError,"TERMINAL_CLOCK_REVERSED"):
                    engine.step(usage=self.usage,synthetic_supervisor=self.producer)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"FAILED")

    def test_mutation_during_verification_rejected(self):
        def corrupt(reg,i,s,t):
            (self.root/f"block_{i:04d}"/s/"synthetic.txt").write_bytes(b"changed")
            return self.evidence(i,s,t)
        with patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=corrupt):
            with self.cycle() as engine:
                self.now=self.at(2)
                engine.record_elapsed_missed()
                with self.assertRaisesRegex(ValueError,"SNAPSHOT_CHANGED"):
                    engine.step(usage=self.usage,synthetic_supervisor=self.producer)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][-1]["state"],"FAILED")

if __name__=="__main__":
    unittest.main()
