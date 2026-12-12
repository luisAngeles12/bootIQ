"""Synthetic integration only: no broker, trading, or financial outcomes."""
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from plan_c8_propuesto_v2 import propose
from coordinador_c8_offline_v2 import prepare, validate_proposal
from ejecutor_c8_simulado_v2 import C8SyntheticExecutor, run_schedule
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from registro_captura_desarrollo_v2 import Journal
from auditar_cobertura_c8_v2 import audit_c8

class Tests(unittest.TestCase):
    def test_mixed_terminal_horizon(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"dataset"
            lock=Path(tmp)/"pilot.lock"
            start=1797206400
            ns=10**9
            proposal=propose(start,now=start-60)
            plan=validate_proposal(proposal)
            clock=[(start-60)*ns]
            usage=lambda p:SimpleNamespace(free=100*1024**3)
            prepare(root,proposal,now_ns=clock[0],lock_path=lock,usage=usage)
            def digest():
                return hashlib.sha256((root/"progress.json").read_bytes()).hexdigest()
            def engine():
                return C8SyntheticExecutor(root,proposal,now=lambda:clock[0],
                    expected_progress_sha256=digest(),lock_path=lock)
            def producer(path,budget):
                i=int(path.name.split("_")[1])
                d=path/f"supervisor_{i:032x}"
                session=d/"attempt_01"/f"pilot_{i:032x}"
                session.mkdir(parents=True)
                (session/"synthetic").write_bytes(b"test fixture")
                return dict(status="ACCEPTED")
            def receipt(reg,i,s,t):
                stamp=(plan.bounds(i)[0]+2)*ns
                return dict(first_receive_ns=stamp,last_receive_ns=stamp,records=1,
                    manifest_sha256=f"{i+1:064x}",session=f"pilot_{i:032x}",
                    supervisor=s,stored_bytes=12)
            def interrupted(path,budget):
                (path/"partial").write_bytes(b"partial")
                raise KeyboardInterrupt()
            with patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=receipt):
                with engine() as e:
                    clock[0]=(start+2)*ns
                    e.step(usage=usage,synthetic_supervisor=producer)
                    clock[0]=(start+902)*ns
                    with self.assertRaises(KeyboardInterrupt):
                        e.step(usage=usage,synthetic_supervisor=interrupted)
                clock[0]=(plan.bounds(1918)[0]+2)*ns
                events=[]
                with engine() as e:
                    self.assertEqual(e.target,1919)
                    def wait(stamp):
                        clock[0]=max(clock[0],stamp)
                    r=run_schedule(e,wait=wait,
                        step=lambda:e.step(usage=usage,synthetic_supervisor=producer),
                        emit=events.append)
                self.assertEqual((r["complete_blocks"],r["failed_blocks"],r["missed_blocks"]),(2,1,1917))
                self.assertEqual(r["summary"]["records"],2)
                self.assertEqual((root/"block_0001"/"partial").read_bytes(),b"partial")
                self.assertEqual(events[-2]["phase"],"COMMITTED")
                def coverage(path,p,i):
                    return dict(index=i,sufficient=True,evidence=receipt(None,i,
                        f"supervisor_{i:032x}",clock[0]))
                with patch("auditar_cobertura_c8_v2.inspect_coverage",side_effect=coverage):
                    final=audit_c8(root,proposal,now_ns=clock[0],
                        expected_progress_sha256=digest(),lock_path=lock)
                self.assertEqual(final["coverage"]["sufficient_blocks"],2)
                self.assertFalse(final["coverage"]["proposed_threshold_met"])
                self.assertFalse(final["authorizes_collection"])
                self.assertTrue(final["evidence_unchanged"])
                self.assertTrue(final["evaluation_sealed"])

if __name__=="__main__":
    unittest.main()
