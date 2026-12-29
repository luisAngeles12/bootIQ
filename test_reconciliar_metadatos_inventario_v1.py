import copy
import unittest
from revisar_inventario_pendiente_v1 import triage
from reconciliar_metadatos_inventario_v1 import reconcile
from test_revisar_inventario_pendiente_v1 import fixture, SESSION, HASH


def reports():
    inv = fixture()
    meta = triage(inv)
    meta["review"][0].update(inspection="JSON_PARSED_UNVERIFIED",
                            sha256="d"*64,matching_session_refs=[SESSION],
                            matching_manifest_refs=[HASH])
    meta["inspections"] = {"JSON_PARSED_UNVERIFIED":1,"NOT_INSPECTED":2}
    return inv, meta


class ReconciliationTest(unittest.TestCase):
    def test_consistent_not_certified(self):
        inv, meta = reports()
        r = reconcile(inv, meta)
        self.assertEqual(r["counts"]["CONSISTENT_REPORTED_REFERENCES"],1)
        self.assertEqual(r["consistent_session_refs"],1)
        self.assertEqual(r["resolved_count"],0)
        self.assertFalse(r["global_boundary_certified"])

    def test_session_only(self):
        inv, meta = reports()
        meta["review"][0]["matching_manifest_refs"] = []
        self.assertEqual(reconcile(inv,meta)["counts"]["SESSION_ONLY"],1)

    def test_manifest_only_is_conflict(self):
        inv, meta = reports()
        meta["review"][0]["matching_session_refs"] = []
        self.assertEqual(reconcile(inv,meta)["counts"]["MANIFEST_SESSION_CONFLICT"],1)

    def test_unknown_reference_rejected(self):
        inv, meta = reports()
        meta["review"][0]["matching_manifest_refs"] = ["e"*64]
        with self.assertRaisesRegex(ValueError,"INVALID_REFERENCE"):
            reconcile(inv,meta)

    def test_missing_row_rejected(self):
        inv, meta = reports()
        meta["review"].pop()
        with self.assertRaisesRegex(ValueError,"MISSING_REVIEW_ROWS"):
            reconcile(inv,meta)

    def test_duplicate_row_rejected(self):
        inv, meta = reports()
        meta["review"][1] = copy.deepcopy(meta["review"][0])
        with self.assertRaisesRegex(ValueError,"UNKNOWN_OR_DUPLICATE_REVIEW"):
            reconcile(inv,meta)

    def test_flags_and_summary_rejected(self):
        inv, meta = reports()
        meta["global_boundary_certified"] = True
        with self.assertRaisesRegex(ValueError,"METADATA_BASELINE_MISMATCH"):
            reconcile(inv,meta)
        inv, meta = reports()
        meta["inspections"] = {"NOT_INSPECTED":3}
        with self.assertRaisesRegex(ValueError,"INSPECTION_COUNT_MISMATCH"):
            reconcile(inv,meta)

    def test_path_metadata_tampering(self):
        inv, meta = reports()
        meta["review"][0]["path_session_hints"] = []
        with self.assertRaisesRegex(ValueError,"REVIEW_BASELINE_MISMATCH"):
            reconcile(inv,meta)

    def test_uninspected_evidence_rejected(self):
        inv, meta = reports()
        meta["review"][1]["matching_session_refs"] = [SESSION]
        with self.assertRaisesRegex(ValueError,"UNEXPECTED_UNINSPECTED_EVIDENCE"):
            reconcile(inv,meta)


if __name__ == "__main__":
    unittest.main()
