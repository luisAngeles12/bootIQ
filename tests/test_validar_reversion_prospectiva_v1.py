import json
import unittest
from unittest.mock import patch
from validar_reversion_prospectiva_v1 import (
    slots,plan,validate_plan,digest,score,preflight,evaluate,KNOWN_CONSUMED,MIN_KNOWN_BOUNDARY_NS,DAYS,
)
from tests.test_evaluar_reversion_contraria_v1 import row,report,MATCH,LOSS

def fixture(win_count=16,per_day=20,eligible=4000):
    days=slots("2027-01-01",14)
    reports=[]
    for i,s in enumerate(days):
        ident=f"s{i}"
        rows=[row(minute=s["start"]+60*j,session=ident,label=MATCH if j<win_count else LOSS)
              for j in range(per_day)]
        reports.append(report(rows,ident))
    return reports,eligible,[s["day"] for s in days]

def inventory(certified=True):
    return json.dumps(dict(max_timestamp_ns=MIN_KNOWN_BOUNDARY_NS,global_boundary_certified=certified,
                           authorizes_trades=False,authorizes_learning=False,
                           status="AUDITED_SOURCE_INVENTORY",review=[],needs_review_count=0,
                           sources=[dict(manifest_sha256=h,max_timestamp_ns=MIN_KNOWN_BOUNDARY_NS) for h in sorted(KNOWN_CONSUMED)])).encode()

class Tests(unittest.TestCase):
    def test_inventory_and_future_horizon_required(self):
        with self.assertRaisesRegex(ValueError,"NOT_CERTIFIED"):
            plan("2027-01-01",14,inventory(False),now=0)
        with self.assertRaisesRegex(ValueError,"NOT_FUTURE"):
            plan("2027-01-01",14,inventory(),now=2000000000)
    def test_plan_tampering_detected(self):
        inv=inventory()
        p=plan("2027-01-01",14,inv,now=0)
        raw=json.dumps(p).encode()
        validate_plan(p,digest(raw),raw,inv)
        p["slots"].pop()
        raw=json.dumps(p).encode()
        with self.assertRaisesRegex(ValueError,"PLAN_OR_CODE_CHANGED"):
            validate_plan(p,digest(raw),raw,inv)
    def test_consumed_manifest_and_missing_slot_fail_before_reads(self):
        with self.assertRaisesRegex(ValueError,"CONSUMED_OR_DUPLICATE"):
            preflight(slots("2027-01-01",14)[0],"not-a-path",next(iter(KNOWN_CONSUMED)),0,set())
        p=plan("2027-01-01",14,inventory(),now=0)
        with patch("validar_reversion_prospectiva_v1.compare") as replay:
            with self.assertRaisesRegex(ValueError,"INCOMPLETE_OR_DUPLICATE"):
                evaluate(p,[])
            replay.assert_not_called()
    def test_full_synthetic_horizon_meets_math_only(self):
        r=score(*fixture())
        self.assertEqual(r["status"],"REVIEW_REQUIRED")
        self.assertEqual(r["selected"],20*DAYS)
        self.assertEqual(r["chronological_blocks"]["complete_blocks"],DAYS)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
    def test_favorable_tiny_sample_is_inconclusive(self):
        r=score(*fixture(win_count=2,per_day=2))
        self.assertEqual(r["status"],"INCONCLUSIVE")
        self.assertIn("INSUFFICIENT_OUTCOMES",r["sample_reasons"])
    def test_coverage_and_performance_failure(self):
        r=score(*fixture(win_count=10,eligible=100000))
        self.assertEqual(r["status"],"FAIL")
        self.assertIn("COVERAGE_BELOW_5_PERCENT",r["performance_failures"])
        self.assertIn("RATE_BELOW_60_PERCENT",r["performance_failures"])
    def test_blocks_cross_days_without_selecting_winners(self):
        r=score(*fixture(win_count=10,per_day=10,eligible=2000))
        self.assertEqual(r["chronological_blocks"]["complete_blocks"],DAYS//2)
        self.assertEqual(r["status"],"REVIEW_REQUIRED")
    def test_unverified_is_inconclusive_and_not_win(self):
        reports,eligible,days=fixture()
        s=reports[0]["signals"];s[0]["labels"]["100"]="UNVERIFIED"
        reports[0]=report(s,"s0")
        r=score(reports,eligible,days)
        self.assertIn("UNVERIFIED_OUTCOMES",r["sample_reasons"])
        self.assertEqual(r["status"],"INCONCLUSIVE")

    def test_cannot_omit_known_prior_boundary(self):
        inv=json.loads(inventory())
        inv["max_timestamp_ns"]-=1
        with self.assertRaisesRegex(ValueError,"INVENTORY_BOUNDARY_MISMATCH"):
            plan("2027-01-01",14,json.dumps(inv).encode(),now=0)

    def test_certified_boolean_does_not_override_unresolved_review(self):
        inv=json.loads(inventory())
        for overrides in (
            {"review":[{"reason":"INCOMPLETE_CAPTURE_UNSEALED_SUFFIX"}],"needs_review_count":1},
            {"review":[],"needs_review_count":1},
            {"review":[{"reason":"UNPARSED_RESEARCH_ARTIFACT"}],"needs_review_count":0},
            {"needs_review_count":False},
            {"review":None},
        ):
            with self.subTest(overrides=overrides), self.assertRaisesRegex(ValueError,"REVIEW_PENDING"):
                plan("2027-01-01",14,json.dumps(dict(inv,**overrides)).encode(),now=0)

    def test_requires_explicit_audited_status(self):
        inv=json.loads(inventory())
        inv["status"]="LOCAL_SOURCE_INVENTORY_REVIEW_REQUIRED"
        with self.assertRaisesRegex(ValueError,"STATUS_NOT_AUDITED"):
            plan("2027-01-01",14,json.dumps(inv).encode(),now=0)

    def test_stale_previous_boundary_is_rejected(self):
        inv=json.loads(inventory())
        old=1797789060000000000
        inv["max_timestamp_ns"]=old
        for source in inv["sources"]:source["max_timestamp_ns"]=old
        with self.assertRaisesRegex(ValueError,"BOUNDARY_MISMATCH"):
            plan("2027-01-01",14,json.dumps(inv).encode(),now=0)
