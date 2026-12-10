import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import diagnostico_multibloque_v2 as d

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"diagnostic"
        self.start=1796860800
        self.ns=self.start*d.NS
        self.calls=[]
        for p in (
            patch.dict(sys.modules,{"config":SimpleNamespace(MODO_CUENTA="PRACTICE")}),
            patch.object(d,"DEFAULT_LOCK",Path(tmp.name)/"pilot.lock"),
            patch.object(d.time,"time_ns",side_effect=lambda:self.ns),
            patch.object(d.time,"sleep",side_effect=self.sleep),
        ):
            p.start()
            self.addCleanup(p.stop)

    def sleep(self,seconds):
        self.ns+=round(seconds*d.NS)

    def fake_cycle(self,root,plan,**kw):
        index=plan.position(self.ns)[1]
        _,end=plan.bounds(index)
        block=root/f"block_{index:04d}"
        session=block/("supervisor_"+"a"*32)/"attempt_01"/("pilot_"+"b"*32)
        session.mkdir(parents=True)
        result=kw["synthetic_supervisor"](block,{"deadline_ns":end*d.NS,"seconds":838})
        self.assertEqual(result["status"],"ACCEPTED")
        self.calls.append(index)
        self.ns+=790*d.NS
        return dict(status="SYNTHETIC_RECORDED",index=index,
                    summary={"verified_blocks":index+1,"records":10*(index+1)})

    def test_four_blocks(self):
        with patch.object(d,"cycle",side_effect=self.fake_cycle), patch.object(d,"supervise",return_value={"status":"ACCEPTED"}) as sup, patch.object(d,"inspect_coverage",return_value={"sufficient":True,"evidence":{"records":10}}), patch.object(d,"EvidenceRegistry") as reg:
            reg.return_value.verify_registry.return_value={"verified_blocks":4,"records":40}
            result=d.diagnostic(self.root,start=self.start)
        self.assertEqual(self.calls,[0,1,2,3])
        self.assertEqual(sup.call_count,4)
        self.assertEqual(result["status"],"MULTIBLOCK_DIAGNOSTIC_VERIFIED")
        self.assertEqual(result["sufficient_blocks"],4)
        self.assertFalse(result["authorizes_collection"])
        self.assertFalse(result["coverage_certified"])
        self.assertFalse(result["authorizes_trades"])
        self.assertFalse(result["authorizes_learning"])
        self.assertTrue(result["evaluation_sealed"])
        self.assertTrue((self.root/"diagnostic_report.json").is_file())

    def test_late_start_never_launches(self):
        self.ns+=21*d.NS
        with patch.object(d,"cycle") as c:
            result=d.diagnostic(self.root,start=self.start)
            c.assert_not_called()
        self.assertEqual(result["status"],"STOP_MISSED_DIAGNOSTIC_BLOCK")

    def test_rejected_cycle_stops(self):
        with patch.object(d,"cycle",return_value={"status":"SYNTHETIC_REJECTED","index":0}) as c:
            result=d.diagnostic(self.root,start=self.start)
            c.assert_called_once()
        self.assertEqual(result["status"],"STOP_DIAGNOSTIC_CYCLE")

    def test_invalid_start(self):
        with self.assertRaisesRegex(ValueError,"INVALID_DIAGNOSTIC_START"):
            d.diagnostic(self.root,start=self.start+1)

    def test_real_refused(self):
        with patch.dict(sys.modules,{"config":SimpleNamespace(MODO_CUENTA="REAL")}), patch.object(d,"cycle") as c:
            with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
                d.diagnostic(self.root,start=self.start)
            c.assert_not_called()

    def test_existing_root_refused(self):
        self.root.mkdir()
        with patch.object(d,"cycle") as c:
            with self.assertRaisesRegex(ValueError,"NEW_DIAGNOSTIC_ROOT_REQUIRED"):
                d.diagnostic(self.root,start=self.start)
            c.assert_not_called()

    def test_far_future_refuses_without_sleep(self):
        with patch.object(d,"cycle") as c:
            result=d.diagnostic(self.root,start=self.start+1800)
            c.assert_not_called()
        self.assertEqual(result["status"],"STOP_START_TOO_FAR")
        self.assertEqual(self.ns,self.start*d.NS)

    def test_overrun_stops_without_shifting_horizon(self):
        def delayed(root,plan,**kw):
            result=self.fake_cycle(root,plan,**kw)
            self.ns+=150*d.NS
            return result
        with patch.object(d,"cycle",side_effect=delayed), patch.object(d,"supervise",return_value={"status":"ACCEPTED"}) as sup, patch.object(d,"inspect_coverage",return_value={"sufficient":True,"evidence":{"records":10}}):
            result=d.diagnostic(self.root,start=self.start)
        self.assertEqual(result["status"],"STOP_MISSED_DIAGNOSTIC_BLOCK")
        self.assertEqual(self.calls,[0])
        self.assertEqual(sup.call_count,1)
        self.assertEqual(result["plan"]["start"],self.start)
        self.assertEqual(result["plan"]["end"],self.start+3600)

    def test_insufficient_block_retained_not_certified(self):
        with patch.object(d,"cycle",side_effect=self.fake_cycle), patch.object(d,"supervise",return_value={"status":"ACCEPTED"}), patch.object(d,"inspect_coverage",return_value={"sufficient":False,"evidence":{"records":10}}), patch.object(d,"EvidenceRegistry") as reg:
            reg.return_value.verify_registry.return_value={"verified_blocks":4,"records":40}
            result=d.diagnostic(self.root,start=self.start)
        self.assertEqual(result["status"],"MULTIBLOCK_DIAGNOSTIC_VERIFIED")
        self.assertEqual(result["sufficient_blocks"],0)
        self.assertFalse(result["coverage_certified"])

    def test_final_record_mismatch_raises(self):
        with patch.object(d,"cycle",side_effect=self.fake_cycle), patch.object(d,"supervise",return_value={"status":"ACCEPTED"}), patch.object(d,"inspect_coverage",return_value={"sufficient":True,"evidence":{"records":10}}), patch.object(d,"EvidenceRegistry") as reg:
            reg.return_value.verify_registry.return_value={"verified_blocks":4,"records":39}
            with self.assertRaisesRegex(ValueError,"DIAGNOSTIC_RECORD_COUNT"):
                d.diagnostic(self.root,start=self.start)
        import json
        saved=json.loads((self.root/"diagnostic_report.json").read_text())
        self.assertEqual(saved["status"],"DIAGNOSTIC_IN_PROGRESS")

if __name__=="__main__":
    unittest.main()
