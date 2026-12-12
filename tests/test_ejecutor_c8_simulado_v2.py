import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from plan_c8_propuesto_v2 import propose
from coordinador_c8_offline_v2 import prepare,validate_proposal
from ejecutor_c8_simulado_v2 import C8SyntheticExecutor,run_schedule
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from registro_captura_desarrollo_v2 import Journal

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.start=1797206400
        self.clock=(self.start-60)*10**9
        self.proposal=propose(self.start,now=self.start-60)
        self.plan=validate_proposal(self.proposal)
        self.usage=lambda p:SimpleNamespace(free=100*1024**3)
        prepare(self.root,self.proposal,now_ns=self.clock,lock_path=self.lock,usage=self.usage)
        self.events=[]

    def engine(self):
        digest=hashlib.sha256((self.root/"progress.json").read_bytes()).hexdigest()
        return C8SyntheticExecutor(self.root,self.proposal,now=lambda:self.clock,
                                   expected_progress_sha256=digest,lock_path=self.lock)

    def evidence(self,i,s,t):
        return dict(first_receive_ns=t,last_receive_ns=t,records=10,
                    manifest_sha256=f"{i+1:064x}",session=f"pilot_{i:032x}",
                    supervisor=s,stored_bytes=100)

    def test_late_admission(self):
        with self.engine() as e:
            def late(t):
                self.clock=t+30*10**9
            with self.assertRaisesRegex(ValueError,"SCHEDULE_ADMISSION_EXPIRED"):
                run_schedule(e,wait=late,step=lambda:self.fail("unexpected step"),emit=self.events.append)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"],[])

    def test_interrupt_and_recover(self):
        with self.engine() as e:
            self.clock=(self.start+2)*10**9
            def interrupt(path,budget):
                (path/"partial").write_bytes(b"partial")
                raise KeyboardInterrupt()
            with self.assertRaises(KeyboardInterrupt):
                e.step(usage=self.usage,synthetic_supervisor=interrupt)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][0]["state"],"RUNNING")
        self.clock=(self.start+900+2)*10**9
        with self.engine() as e:
            self.assertEqual(e.target,2)
            self.assertEqual(e.verifier.blocks[0]["state"],"FAILED")
        self.assertEqual((self.root/"block_0000"/"partial").read_bytes(),b"partial")

    def test_committed_progress_before_stop(self):
        def producer(path,budget):
            (path/"supervisor_00000000000000000000000000000000").mkdir()
            return dict(status="ACCEPTED")
        t=(self.start+2)*10**9
        with patch.object(EvidenceRegistry,"_verified",return_value=self.evidence(0,"supervisor_"+"0"*32,t)):
            with self.engine() as e:
                def wait(stamp):
                    self.clock=stamp
                    if stamp>t:
                        raise KeyboardInterrupt()
                with self.assertRaises(KeyboardInterrupt):
                    run_schedule(e,wait=wait,step=lambda:e.step(usage=self.usage,synthetic_supervisor=producer),emit=self.events.append)
        self.assertEqual([x["phase"] for x in self.events],["WAITING","PROCESSING","COMMITTED","WAITING"])
        self.assertEqual(self.events[2]["recorded_blocks"],1)
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][0]["state"],"COMPLETE")

if __name__=="__main__":
    unittest.main()
