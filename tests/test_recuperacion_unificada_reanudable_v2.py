import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from recuperacion_unificada_offline_v2 import UnifiedOfflineCycle
from benchmark_reconciliacion_v2 import snapshot

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.lock=Path(tmp.name)/"pilot.lock"
        self.plan=Plan(start=1796860800,end=1796864400,max_attempts=1)
        self.j=Journal(self.root,self.plan)
        self.j.begin(0,self.at(0))
        self.e=dict(first_receive_ns=self.at(0),last_receive_ns=self.at(0),records=10,
                    manifest_sha256="1"*64,session="pilot_"+"0"*32,
                    supervisor="supervisor_"+"0"*32,stored_bytes=100)
        self.j.complete(0,self.e)
        p=self.root/"block_0000"
        p.mkdir()
        self.sample=p/"sample"
        self.sample.write_bytes(b"original")
        self.j.begin(1,self.at(1))
        p=self.root/"block_0001"
        p.mkdir()
        self.partial=p/"partial"
        self.partial.write_bytes(b"partial")
        self.now=self.at(2)
        self.original=hashlib.sha256(self.j.path.read_bytes()).hexdigest()

    def at(self,i):
        return (self.plan.start+900*i+2)*10**9

    def cycle(self,digest=None):
        return UnifiedOfflineCycle(self.root,self.plan,now=lambda:self.now,
            expected_progress_sha256=self.original if digest is None else digest,lock_path=self.lock)

    def verified(self,reg,i,s,t):
        self.assertEqual(i,0)
        for lock in (self.lock,self.lock.with_name(".intravela_v2.supervisor.lock"),reg.lock):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                with CaptureLock(lock):
                    pass
        return dict(self.e)

    def test_one_initial_and_independent_final(self):
        with patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=self.verified) as check:
            with self.cycle() as engine:
                self.assertEqual(check.call_count,1)
                self.assertEqual(engine.target,3)
                self.assertEqual(engine.recovery["transitions"],[dict(index=1,state="FAILED")])
                self.now=self.at(4)
                engine.record_elapsed_missed()
                engine.record_elapsed_missed()
                final=engine.finalize()
                self.assertEqual(check.call_count,2)
                self.assertEqual(final["summary"]["records"],10)
                self.assertTrue(final["evaluation_sealed"])
                self.assertFalse(final["authorizes_trades"])
        self.assertEqual(self.partial.read_bytes(),b"partial")

    def test_clock_crossing_during_reconciliation(self):
        def slow(reg,i,s,t):
            result=self.verified(reg,i,s,t)
            self.now=self.at(3)
            return result
        with patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=slow):
            with self.cycle() as engine:
                self.assertIsNone(engine.target)
                self.assertEqual([b["state"] for b in engine.verifier.blocks],["COMPLETE","FAILED","MISSED"])

    def test_mutation_during_reconciliation_rejected(self):
        def corrupt(reg,i,s,t):
            self.sample.write_bytes(b"changed")
            return dict(self.e)
        with patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=corrupt):
            with self.assertRaises(ValueError):
                with self.cycle():
                    pass
        self.assertEqual(hashlib.sha256(self.j.path.read_bytes()).hexdigest(),self.original)
        with CaptureLock(self.lock):
            pass

    def test_stale_digest(self):
        before=snapshot(self.root)
        with self.assertRaisesRegex(ValueError,"PROGRESS_DIGEST_MISMATCH"):
            with self.cycle("0"*64):
                pass
        self.assertEqual(snapshot(self.root),before)

    def test_interruption_before_commit(self):
        before=snapshot(self.root)
        with patch.object(EvidenceRegistry,"_verified",autospec=True,side_effect=self.verified):
            with patch.object(Journal,"_commit",side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    with self.cycle():
                        pass
        self.assertEqual(snapshot(self.root),before)
        with CaptureLock(self.lock):
            pass

    def test_active_pilot_rejected(self):
        before=snapshot(self.root)
        with CaptureLock(self.lock):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_LOCK_UNAVAILABLE"):
                with self.cycle():
                    pass
        self.assertEqual(snapshot(self.root),before)
