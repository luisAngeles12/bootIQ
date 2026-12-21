import unittest
import json
import tempfile
from pathlib import Path
from auditar_informes_intravela_v1 import inspect_report,inspect_inventory

class TestSidecar(unittest.TestCase):
    def setUp(self):
        self.s=dict(session="pilot_test",records=10,kind="SEALED_INTRAVELA_DEVELOPMENT",manifest_sha256="a"*64)
        self.r=dict(session="pilot_test",records=10,manifest_sha256="a"*64,status="PILOT_ACCEPTED",
                    authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)
    def test_matching_accepted(self):
        self.assertEqual(inspect_report(self.r,self.s,kind="audit")["status"],"LINKED_ACCEPTED_REPORT")
    def test_invalid_identity(self):
        for k,v in [("session","pilot_other"),("manifest_sha256","b"*64),("records",11),("authorizes_trades",True)]:
            with self.subTest(k=k),self.assertRaises(ValueError):
                inspect_report(dict(self.r,**{k:v}),self.s,kind="audit")
    def test_incomplete_not_accepted(self):
        with self.assertRaises(ValueError):
            inspect_report(self.r,dict(self.s,kind="LOCAL_SEALED_PREFIX"),kind="audit")
    def test_interruption_keeps_suffix_unverified(self):
        r=dict(self.r,status="CAPTURE_INTERRUPTED",accepted=15,written=10,ignored=5)
        s=dict(self.s,kind="LOCAL_SEALED_PREFIX")
        result=inspect_report(r,s,kind="failure")
        self.assertFalse(result["suffix_verified"])
        self.assertEqual(result["accepted_minus_written"],5)
    def test_interruption_bad_counts(self):
        r=dict(self.r,status="CAPTURE_INTERRUPTED",accepted=9,written=10,ignored=0)
        with self.assertRaises(ValueError):
            inspect_report(r,dict(self.s,kind="LOCAL_SEALED_PREFIX"),kind="failure")
    def test_failure_only_audit_is_not_proof(self):
        self.assertEqual(inspect_report(dict(self.r,status="PILOT_FAILED"),self.s,kind="audit")["status"],
                         "INSUFFICIENT_REPORT_EVIDENCE")

    def test_inventory_diagnostics_preserve_pending_and_seed_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"data").mkdir()
            rel="data/pilot_test_audit.json"
            (root/rel).write_text(json.dumps(self.r))
            s=dict(self.s,source="data/pilot_test")
            s.pop("session")
            inv={"sources":[s],"review":[{"path":rel,"reason":"UNPARSED_RESEARCH_ARTIFACT"}]}
            result=inspect_inventory(root,inv)
            self.assertEqual(result["counts"],{"LINKED_ACCEPTED_REPORT":1})
            self.assertFalse(result["global_boundary_certified"])
            self.assertFalse(result["inventory_modified"])
            self.assertEqual(len(inv["review"]),1)
