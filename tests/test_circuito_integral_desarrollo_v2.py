"""Synthetic storage integration; no broker, no subprocess, no real market data."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from bloqueo_intravela_v2 import CaptureLock
from almacenar_intravela_v2 import SegmentWriter, file_digest, atomic_json
from esquema_intravela_v2 import normalize
from plan_captura_desarrollo_v2 import Plan
from coordinador_captura_desarrollo_v2 import Coordinator
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry

class Tests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)/"synthetic"
        self.plan = Plan()
        self.ns = self.plan.start*10**9
        self.c = Coordinator(self.root,self.plan)
        self.registry = EvidenceRegistry(self.root,self.plan)
        self.supervisor = "supervisor_"+"a"*32
        self.session = "pilot_"+"b"*32
        self.usage = lambda p: SimpleNamespace(free=20*1024**3)

    def prepare(self, offset=1):
        self.assertEqual(self.c.step(self.ns,usage=self.usage)["status"],
                         "OFFLINE_ADMISSION_ONLY")
        with CaptureLock(self.c.lock):
            Journal(self.root,self.plan).begin(0,self.ns)
            sup = self.root/"block_0000"/self.supervisor
            dest = sup/"attempt_01"
            dest.mkdir(parents=True)
            writer = SegmentWriter(dest,self.session,compression_level=6)
            for i in range(2):
                ts = self.ns+(offset+i)*10**9
                writer.append(normalize(json.dumps({"name":"timeSync","msg":ts//1000000}),
                    ids={},receive_ns=ts,monotonic_ns=i*10**9,
                    session=self.session,sequence=i+1))
            writer.finish(complete=True)
            self.path = dest/self.session
            self.audit = dest/(self.session+"_audit.json")
            atomic_json(self.audit,dict(status="PILOT_ACCEPTED",session=self.session,
                manifest_sha256=file_digest(self.path/"manifest.json"),records=2,
                balance_initial=100,balance_final=100,authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,
                queue=dict(accepted=2,ignored=0,written=2)))
            atomic_json(sup/"supervisor.json",dict(status="ACCEPTED",
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                attempts=[dict(attempt=1,directory="attempt_01",started_ns=self.ns,
                    ended_ns=self.ns+100*10**9,outcome="ACCEPTED",returncode=0)]))

    def record(self):
        return self.registry.record(0,self.supervisor,self.ns+101*10**9)

    def test_full_circuit(self):
        self.prepare()
        self.assertEqual(self.record()["summary"]["records"],2)
        fresh = Coordinator(self.root,self.plan)
        report = fresh.step(self.ns+900*10**9,usage=self.usage)
        self.assertEqual(report["summary"]["verified_blocks"],1)
        self.assertFalse(report["summary"]["coverage_certified"])
        self.assertEqual(report["index"],1)

    def test_recovery_and_failed_evidence_integrity(self):
        self.prepare(offset=31)
        sup = self.root/"block_0000"/self.supervisor
        with CaptureLock(self.c.lock):
            (sup/"attempt_01").rename(sup/"attempt_02")
            failed = sup/"attempt_01"
            failed.mkdir()
            session = "pilot_"+"c"*32
            atomic_json(failed/(session+"_audit.json"),dict(
                status="PILOT_FAILED",session=session))
            diagnostic = failed/(session+"_failure.json")
            failure = dict(session=session,status="CAPTURE_INTERRUPTED",
                reason="SESSION_LOST",consumer_alive=False,
                accepted=2,ignored=0,written=2)
            atomic_json(diagnostic,failure)
            report_path = sup/"supervisor.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            accepted = dict(report["attempts"][0],attempt=2,
                directory="attempt_02",started_ns=self.ns+25*10**9)
            report["attempts"] = [dict(attempt=1,directory="attempt_01",
                started_ns=self.ns,ended_ns=self.ns+20*10**9,
                outcome="RETRY_CONNECTION_LOST",returncode=1),accepted]
            atomic_json(report_path,report)
        self.assertEqual(self.record()["summary"]["records"],2)
        self.assertEqual(self.c.step(self.ns+900*10**9,usage=self.usage)
                         ["summary"]["verified_blocks"],1)
        atomic_json(diagnostic,dict(failure,extra="tampered"))
        with self.assertRaisesRegex(ValueError,"PERSISTED_EVIDENCE_MISMATCH"):
            self.c.step(self.ns+900*10**9,usage=self.usage)

    def test_corrupt_before_record(self):
        self.prepare()
        with next(self.path.glob("*.gz")).open("ab") as f:
            f.write(b"corrupt")
        with self.assertRaises(ValueError):
            self.record()
        self.assertEqual(Journal(self.root,self.plan).data["blocks"][0]["state"],"RUNNING")

    def test_corrupt_after_record(self):
        self.prepare()
        self.record()
        with next(self.path.glob("*.gz")).open("ab") as f:
            f.write(b"corrupt")
        with self.assertRaises(ValueError):
            self.c.step(self.ns+900*10**9,usage=self.usage)

    def test_receipt_outside_attempt(self):
        self.prepare(offset=101)
        with self.assertRaisesRegex(ValueError,"RECEIPT_OUTSIDE_ATTEMPT"):
            self.record()


    def test_supervisor_report_changed_after_record(self):
        self.prepare()
        self.record()
        report_path = self.root/"block_0000"/self.supervisor/"supervisor.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        report["attempts"][0]["ended_ns"] += 1
        atomic_json(report_path,report)
        with self.assertRaisesRegex(ValueError,"PERSISTED_EVIDENCE_MISMATCH"):
            self.c.step(self.ns+900*10**9,usage=self.usage)

if __name__ == "__main__":
    unittest.main()
