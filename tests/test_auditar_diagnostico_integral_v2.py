import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from auditar_diagnostico_integral_v2 import audit_diagnostic
from almacenar_intravela_v2 import SegmentWriter, atomic_json, file_digest
from esquema_intravela_v2 import normalize

NS = 10**9

class Tests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        lock = patch("auditar_diagnostico_integral_v2.DEFAULT_LOCK",base/"capture.lock")
        lock.start()
        self.addCleanup(lock.stop)
        self.root = base/("supervisor_"+"a"*32)
        dest = self.root/"attempt_01"
        dest.mkdir(parents=True)
        session = "pilot_"+"b"*32
        start = 1796860800*NS
        writer = SegmentWriter(dest,session,compression_level=6)
        for i in range(2):
            ts = start+(i+1)*NS
            writer.append(normalize(json.dumps({"name":"timeSync","msg":ts//1000000}),
                ids={},receive_ns=ts,monotonic_ns=i*NS,session=session,sequence=i+1))
        writer.finish(complete=True)
        self.session = dest/session
        atomic_json(dest/(session+"_audit.json"),dict(status="PILOT_ACCEPTED",
            session=session,records=2,manifest_sha256=file_digest(self.session/"manifest.json"),
            balance_initial=100,balance_final=100,authorizes_trades=False,
            authorizes_learning=False,evaluation_sealed=True,
            queue=dict(accepted=2,ignored=0,written=2)))
        self.report = dict(status="ACCEPTED",authorizes_trades=False,
            authorizes_learning=False,evaluation_sealed=True,
            attempts=[dict(attempt=1,directory="attempt_01",started_ns=start,
                ended_ns=start+100*NS,outcome="ACCEPTED",returncode=0)])
        self.save()

    def save(self):
        atomic_json(self.root/"supervisor.json",self.report)

    def test_valid(self):
        result = audit_diagnostic(self.root)
        self.assertEqual(result["status"],"DIAGNOSTIC_VERIFIED")
        self.assertEqual(result["evidence"]["records"],2)
        self.assertFalse(result["authorizes_collection"])
        self.assertFalse(result["coverage_certified"])

    def test_pending(self):
        self.report["status"]="RUNNING"
        self.save()
        with self.assertRaisesRegex(ValueError,"SUPERVISOR_NOT_ACCEPTED"):
            audit_diagnostic(self.root)

    def test_deadline(self):
        attempt=self.report["attempts"][0]
        attempt["ended_ns"]=attempt["started_ns"]+900*NS
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_FINAL_INTERVAL"):
            audit_diagnostic(self.root)

    def test_corrupt_segment(self):
        with next(self.session.glob("*.gz")).open("ab") as f:
            f.write(b"corrupt")
        with self.assertRaises(ValueError):
            audit_diagnostic(self.root)

if __name__=="__main__":
    unittest.main()
