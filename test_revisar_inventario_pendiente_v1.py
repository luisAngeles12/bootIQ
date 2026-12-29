import copy
import json
from pathlib import Path
import tempfile
import unittest
from revisar_inventario_pendiente_v1 import triage

SESSION = "pilot_" + "a"*32
SUP = "supervisor_" + "b"*32
HASH = "c"*64
BASE = "data_test/" + SUP + "/attempt_01/"
AUDIT = BASE + SESSION + "_audit.json"


def fixture():
    return dict(global_boundary_certified=False, authorizes_trades=False,
                authorizes_learning=False, evaluation_sealed=True,
                sources=[dict(source=BASE+SESSION, session=SESSION,
                              manifest_sha256=HASH, max_timestamp_ns=123)],
                review=[dict(path=AUDIT, reason="UNPARSED_RESEARCH_ARTIFACT"),
                        dict(path="data_test/"+SUP+"/supervisor.json", reason="UNPARSED_RESEARCH_ARTIFACT"),
                        dict(path=BASE+SESSION, reason="INCOMPLETE_CAPTURE_UNSEALED_SUFFIX")],
                needs_review_count=3, max_timestamp_ns=123)


class TestTriage(unittest.TestCase):
    def test_hint_never_certifies(self):
        report = triage(fixture())
        self.assertEqual(report["path_hint_count"], 3)
        self.assertEqual(report["resolved_count"], 0)
        self.assertFalse(report["global_boundary_certified"])
        self.assertTrue(all(x["disposition"] == "REVIEW_REQUIRED" for x in report["review"]))

    def test_metadata_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/AUDIT
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps({"session": SESSION, "manifest": HASH, "private": "SECRET_TEST_VALUE"}))
            report = triage(fixture(), d)
            row = report["review"][0]
            self.assertEqual(row["matching_session_refs"], [SESSION])
            self.assertEqual(row["matching_manifest_refs"], [HASH])
            self.assertNotIn("SECRET_TEST_VALUE", json.dumps(report))
            self.assertEqual(report["resolved_count"], 0)
            self.assertEqual(report["review"][1]["inspection"], "UNRESOLVED_JSON")
            self.assertNotIn("inspection", report["review"][2])

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/AUDIT
            p.parent.mkdir(parents=True)
            p.write_text('{"session": "x", "session": "y"}')
            self.assertEqual(triage(fixture(), d)["review"][0]["inspection"], "UNRESOLVED_JSON")

    def test_duplicate_hash(self):
        data = fixture()
        data["sources"].append(copy.deepcopy(data["sources"][0]))
        with self.assertRaisesRegex(ValueError, "INVALID_OR_DUPLICATE_HASH"):
            triage(data)

    def test_path_escape(self):
        for bad in ("../supervisor.json", "/supervisor.json", "C:/supervisor.json", "x\\..\\supervisor.json"):
            with self.subTest(bad=bad):
                data = fixture()
                data["review"][0]["path"] = bad
                with self.assertRaisesRegex(ValueError, "UNSAFE_PATH"):
                    triage(data)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/"outside.json"
            target.write_text(json.dumps({"session": SESSION}))
            p = Path(d)/AUDIT
            p.parent.mkdir(parents=True)
            try:
                p.symlink_to(target)
            except OSError:
                self.skipTest("symlink unavailable")
            self.assertEqual(triage(fixture(), d)["review"][0]["inspection"], "UNRESOLVED_JSON")

    def test_bad_boundary_and_unsafe_flags(self):
        data = fixture()
        data["max_timestamp_ns"] = 124
        with self.assertRaisesRegex(ValueError, "BOUNDARY_MISMATCH"):
            triage(data)
        data = fixture()
        data["authorizes_trades"] = True
        with self.assertRaisesRegex(ValueError, "UNSAFE_INVENTORY"):
            triage(data)

    def test_bad_count_and_duplicate_review(self):
        data = fixture()
        data["needs_review_count"] = 4
        with self.assertRaisesRegex(ValueError, "INCONSISTENT_COUNTS"):
            triage(data)
        data["review"].append(data["review"][0])
        with self.assertRaisesRegex(ValueError, "DUPLICATE_REVIEW"):
            triage(data)


if __name__ == "__main__":
    unittest.main()
