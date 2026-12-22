import copy
import json
import unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
import validar_falsa_ruptura_prospectiva_v1 as v

DAYS=v.prior.slots("2027-01-01",14)
DATES=[s["day"] for s in DAYS]


def sample(i,wins=9,n=10,eligible=100):
    day=DATES[i];start=DAYS[i]["start"]
    session=f"s{i}";sha=f"h{i}"
    rows=[dict(asset="A",minute=start+j*60,regime="MIXTO",receipt_status="CONTEXT_IDENTICAL",
               labels={"100":"DIRECTIONAL_MATCH" if j<wins else "DIRECTIONAL_MISMATCH"}) for j in range(n)]
    base=dict(session=session,manifest_sha256=sha,status="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY",
              authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
              windows={"24":{"coverage":{"evaluated":eligible}}})
    r=dict(session=session,manifest_sha256=sha,status="DEVELOPMENT_RECEIPT_LATENCY_ONLY",
           authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
           confirmatory_evidence=False,baseline_equivalent=True,signals=rows)
    return day,base,r


class Tests(unittest.TestCase):
    def test_all_horizon_pass_math_only(self):
        r=v.score([sample(i) for i in range(25)],DATES)
        self.assertEqual(r["status"],"REVIEW_REQUIRED")
        self.assertEqual(r["selected"],250)
        self.assertFalse(r["confirmatory_evidence"])
        self.assertFalse(r["authorizes_trades"])

    def test_low_density_fails_even_high_match(self):
        r=v.score([sample(i,eligible=1000) for i in range(25)],DATES)
        self.assertEqual(r["status"],"FAIL")
        self.assertIn("COVERAGE_BELOW_5_PERCENT",r["performance_failures"])

    def test_bad_block_not_hidden_by_pooled(self):
        r=v.score([sample(i,wins=4 if i<2 else 10) for i in range(25)],DATES)
        self.assertGreater(r["rate"],.6)
        self.assertIn("BLOCK_BELOW_12",r["performance_failures"])

    def test_no_mid_horizon_promotion(self):
        r=v.score([sample(i) for i in range(20)],DATES)
        self.assertEqual(r["status"],"INCONCLUSIVE")
        self.assertIn("INCOMPLETE_FIXED_HORIZON",r["sample_reasons"])

    def test_collision_before_regime_receipt(self):
        a=sample(0);s=copy.deepcopy(a[2]["signals"][0]);s.update(asset="B",regime="RANGO",receipt_status="CONTEXT_INCOMPLETE")
        a[2]["signals"].append(s)
        r=v.score([a],DATES)
        self.assertEqual(r["selected"],9)

    def test_unverified_kept_and_inconclusive(self):
        a=sample(0);a[2]["signals"][0]["labels"]["100"]="UNVERIFIED"
        r=v.score([a],DATES)
        self.assertEqual(r["selected"],10)
        self.assertIn("UNVERIFIED_OUTCOMES",r["sample_reasons"])

    def test_duplicate_session_rejected(self):
        a=sample(0);b=sample(1);b[2]["session"]=a[2]["session"]
        with self.assertRaises(ValueError):v.score([a,b],DATES)

    def test_incomplete_ledger_before_read(self):
        with patch.object(v.prior,"preflight") as preflight:
            with self.assertRaises(ValueError):v.evaluate({"capture_plan":{"slots":DAYS}},[])
            preflight.assert_not_called()

    def test_preflight_failure_blocks_all_label_reads(self):
        ledger=[dict(day=d,path="not-read",sha256=f"new{i}") for i,d in enumerate(DATES)]
        plan={"capture_plan":{"slots":DAYS,"prior_manifest_sha256":[],"prior_max_timestamp_ns":1}}
        with patch.object(v.prior,"preflight",side_effect=[f"s{i}" for i in range(24)]+[ValueError("LAST_SLOT_FAILED")]), \
             patch.object(v.prior,"compare") as compare:
            with self.assertRaisesRegex(ValueError,"LAST_SLOT_FAILED"):v.evaluate(plan,ledger)
            compare.assert_not_called()

    def test_prior_not_certified(self):
        with self.assertRaisesRegex(ValueError,"PRIOR_INVENTORY_NOT_CERTIFIED"):
            v.create("2027-01-01",14,b'{"max_timestamp_ns":1797972060000000000,"global_boundary_certified":false}')

    @patch.object(v,"hashes",return_value={"test":"a"})
    @patch.object(v.complement,"create",return_value={"capture_plan":{"start_day":"2027-01-01","utc_hour":14,"slots":DAYS}})
    def test_plan_tampering(self,base,hashes):
        p=v.create("2027-01-01",14,b"{}")
        p["rule"]=dict(p["rule"],regime="RANGO")
        raw=json.dumps(p).encode()
        with self.assertRaisesRegex(ValueError,"PLAN_OR_CODE_CHANGED"):
            v.validate(p,v.prior.digest(raw),raw,b"{}")

if __name__=="__main__":unittest.main()
