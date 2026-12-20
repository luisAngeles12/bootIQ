import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from almacenar_intravela_v2 import SegmentWriter
from esquema_intravela_v2 import normalize,SIZES
from piloto_intravela_v2 import audit,ACTIVOS
from diagnosticar_arranque_intravela_v2 import NS
from supervisor_intravela_v2 import assess_startup_probe,supervise

SESSION="pilot_"+"a"*32
OPTIONS=dict(startup_probe=True,attempts=1,total_timeout=1200)
T=1796800000*NS

def dataset(root,seconds,terminal_fault=False):
    w=SegmentWriter(root,SESSION)
    ids={str(i+1):a for i,a in enumerate(ACTIVOS)}
    seq=0
    for t in range(seconds+1):
        now=T+t*NS
        for i in range(len(ACTIVOS)+1):
            seq+=1
            event=now-3*NS if terminal_fault and t==seconds else now
            if i<len(ACTIVOS):
                raw={"name":"candles-generated","msg":{"active_id":i+1,
                    "at":event,"bid":1.1,"ask":1.2,"value":1.15,
                    "candles":{str(s):{"from":(now//NS//s)*s} for s in SIZES}}}
            else:
                raw={"name":"timeSync","msg":event//10**6}
            w.append(normalize(json.dumps(raw),ids=ids,receive_ns=now,monotonic_ns=t*NS,
                               session=SESSION,sequence=seq))
    w.finish(complete=True)
    report=audit(root/SESSION,100,100)
    (root/(SESSION+"_audit.json")).write_text(json.dumps(report))
    return report

class StartupProbeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def test_verified_end_to_end_supervision(self):
        def runner(args,**kw):
            self.assertEqual(args[args.index("--seconds")+1],"900")
            self.assertNotIn("--extended",args)
            dataset(Path(args[args.index("--root")+1]),899)
            return SimpleNamespace(returncode=0)
        r=supervise(self.root,900,runner=runner,clock=lambda:0,**OPTIONS)
        self.assertEqual(r["status"],"STARTUP_PROBE_CONFIRMED")
        self.assertTrue(r["attempts"][0]["startup_probe"]["coverage_sufficient"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        self.assertEqual(len(r["attempts"]),1)

    def test_short_stable_recording_cannot_confirm(self):
        dataset(self.root,100)
        r=assess_startup_probe(self.root)
        self.assertEqual(r["status"],"STARTUP_PROBE_UNCONFIRMED")
        self.assertFalse(r["coverage_sufficient"])
        self.assertEqual(r["diagnostic"]["terminal_status"],"STABILITY_OBSERVED")

    def test_terminal_failure_cannot_confirm(self):
        dataset(self.root,899,terminal_fault=True)
        r=assess_startup_probe(self.root)
        self.assertEqual(r["status"],"STARTUP_PROBE_UNCONFIRMED")
        self.assertTrue(r["coverage_sufficient"])
        self.assertIsNotNone(r["diagnostic"]["first_stability_observation"])
        self.assertEqual(r["diagnostic"]["terminal_status"],"NOT_CONFIRMED")

    def test_tampered_summary_and_hash_rejected(self):
        a=dataset(self.root,100)
        p=self.root/(SESSION+"_audit.json")
        original=json.dumps(a)
        a["startup_diagnostic"]["receipt_span_ns"]=900*NS
        p.write_text(json.dumps(a))
        self.assertEqual(assess_startup_probe(self.root)["status"],"STOP_UNVERIFIED")
        a=json.loads(original)
        a["manifest_sha256"]="0"*64
        p.write_text(json.dumps(a))
        self.assertEqual(assess_startup_probe(self.root)["status"],"STOP_UNVERIFIED")

    def test_wrong_mode_parameters_rejected(self):
        for seconds,overrides in ((899,{}),(900,{"attempts":2}),(900,{"total_timeout":None}),
                                  (900,{"extended":True}),(900,{"resume_index":0})):
            with self.subTest(overrides=overrides),self.assertRaises(ValueError):
                supervise(self.root,seconds,**dict(OPTIONS,**overrides))
        self.assertEqual(list(self.root.iterdir()),[])

    def test_connection_failure_no_retry(self):
        def runner(args,**kw):
            return SimpleNamespace(returncode=1)
        r=supervise(self.root,900,runner=runner,clock=lambda:0,**OPTIONS)
        self.assertEqual(r["status"],"STOP_UNVERIFIED")
        self.assertEqual(len(r["attempts"]),1)

    def test_late_assessment_rejected(self):
        now=[0]
        def runner(args,**kw):
            root=Path(args[args.index("--root")+1])
            (root/"pilot_test_audit.json").write_text(json.dumps(
                dict(session="pilot_test",status="PILOT_ACCEPTED")))
            return SimpleNamespace(returncode=0)
        def assess(path):
            now[0]=1200
            return dict(status="STARTUP_PROBE_CONFIRMED")
        with patch("supervisor_intravela_v2.assess_startup_probe",side_effect=assess):
            r=supervise(self.root,900,runner=runner,clock=lambda:now[0],**OPTIONS)
        self.assertEqual(r["status"],"STOP_TOTAL_TIMEOUT")
