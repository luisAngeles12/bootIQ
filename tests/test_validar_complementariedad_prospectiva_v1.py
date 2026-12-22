import json
import unittest
from unittest.mock import patch
import validar_complementariedad_prospectiva_v1 as v
from tests.test_auditar_complementariedad_v1 import row,triple,MATCH,LOSS

def inventory():
    known=[x for name in (v.SEED,v.REPORTED) for x in json.loads((v.ROOT/name).read_bytes())["sources"]]
    s=list({x["manifest_sha256"]:x for x in known}.values())
    boundary=max(v.prior.MIN_KNOWN_BOUNDARY_NS,*(x["max_timestamp_ns"] for x in s))
    return dict(status="AUDITED_SOURCE_INVENTORY",global_boundary_certified=True,review=[],
                needs_review_count=0,authorizes_trades=False,authorizes_learning=False,
                sources=[dict(x,max_timestamp_ns=boundary) for x in s],
                max_timestamp_ns=boundary)

def raw(obj):return json.dumps(obj).encode()

def fixture(per_day=20,wins=16,denom=100,days=25):
    slots=v.prior.slots("2027-01-01",14)
    triples=[]
    for i,s in enumerate(slots[:days]):
        ident=f"s{i}"
        # Alternate rules at different minutes; no overlap.
        a=[];b=[]
        for j in range(per_day):
            r=row(t=s["start"]+60*j,label=MATCH if j<wins else LOSS,session=ident)
            (a if j%2==0 else b).append(r)
        t=triple(a,b,session=ident,start=s["start"],end=s["end"]-60)
        t[0]["windows"]["24"]["coverage"]["evaluated"]=denom
        t[2]["evaluated"]=denom
        triples.append(t)
    return triples,[x["day"] for x in slots]

class Tests(unittest.TestCase):
    def test_known_sources_and_metadata(self):
        i=inventory();p=v.create("2027-01-01",14,raw(i),now=0)
        self.assertEqual(len(p["capture_plan"]["slots"]),25)
        self.assertFalse(p["authorizes_trades"])
        i["sources"]=[x for x in i["sources"] if x["manifest_sha256"] in v.prior.KNOWN_CONSUMED]
        with self.assertRaisesRegex(ValueError,"CONSUMED_SOURCES_MISSING"):v.create("2027-01-01",14,raw(i),now=0)
        i=inventory();i["sources"][0]["records"]+=1
        with self.assertRaisesRegex(ValueError,"KNOWN_SOURCE_METADATA_MISMATCH"):v.create("2027-01-01",14,raw(i),now=0)
    def test_reported_local_sources_cannot_be_omitted_or_reduced(self):
        i=inventory()
        visible={x["manifest_sha256"] for x in json.loads((v.ROOT/v.SEED).read_bytes())["sources"]}
        reported=json.loads((v.ROOT/v.REPORTED).read_bytes())["sources"]
        source=next(x for x in reported if x["manifest_sha256"] not in visible)
        h=source["manifest_sha256"]
        i["sources"]=[x for x in i["sources"] if x["manifest_sha256"]!=h]
        with self.assertRaisesRegex(ValueError,"CONSUMED_SOURCES_MISSING"):
            v.create("2027-01-01",14,raw(i),now=0)
        i=inventory(); item=next(x for x in i["sources"] if x["manifest_sha256"]==h)
        item["max_timestamp_ns"]=source["max_timestamp_ns"]-1
        with self.assertRaisesRegex(ValueError,"KNOWN_SOURCE_METADATA_MISMATCH"):
            v.create("2027-01-01",14,raw(i),now=0)
    def test_unresolved_inventory_never_creates_plan(self):
        i=inventory();i["global_boundary_certified"]=False
        with self.assertRaisesRegex(ValueError,"NOT_CERTIFIED"):v.create("2027-01-01",14,raw(i),now=0)
        i=inventory();i["review"]=[{"reason":"UNKNOWN"}]
        with self.assertRaisesRegex(ValueError,"REVIEW_PENDING"):v.create("2027-01-01",14,raw(i),now=0)
    def test_hash_and_criteria_frozen(self):
        i=raw(inventory());p=v.create("2027-01-01",14,i,now=0);r=raw(p)
        v.validate(p,v.prior.digest(r),r,i)
        with self.assertRaisesRegex(ValueError,"PLAN_HASH_MISMATCH"):v.validate(p,"0"*64,r,i)
        p["criteria"]=dict(p["criteria"],min_coverage=.02);r=raw(p)
        with self.assertRaisesRegex(ValueError,"PLAN_OR_CODE_CHANGED"):v.validate(p,v.prior.digest(r),r,i)
    def test_extra_code_frozen(self):
        i=raw(inventory());p=v.create("2027-01-01",14,i,now=0);r=raw(p)
        with patch.object(v,"extra_hashes",return_value={"changed":"yes"}):
            with self.assertRaisesRegex(ValueError,"PLAN_OR_CODE_CHANGED"):v.validate(p,v.prior.digest(r),r,i)
    def test_synthetic_full_success_only_review(self):
        r=v.score(*fixture())
        self.assertEqual(r["status"],"REVIEW_REQUIRED")
        self.assertEqual(r["selected"],500)
        self.assertEqual(r["chronological_blocks"]["complete_blocks"],25)
        self.assertFalse(r["authorizes_trades"])
    def test_high_rate_low_coverage_fail(self):
        r=v.score(*fixture(denom=1000))
        self.assertEqual(r["status"],"FAIL")
        self.assertIn("COVERAGE_BELOW_5_PERCENT",r["performance_failures"])
    def test_low_rate_and_bad_blocks(self):
        r=v.score(*fixture(wins=10))
        self.assertEqual(r["status"],"FAIL")
        self.assertIn("RATE_BELOW_60_PERCENT",r["performance_failures"])
        self.assertIn("BLOCK_BELOW_12",r["performance_failures"])
    def test_favorable_tiny_inconclusive(self):
        r=v.score(*fixture(per_day=2,wins=2,days=2))
        self.assertEqual(r["status"],"INCONCLUSIVE")
        self.assertIn("INSUFFICIENT_OUTCOMES",r["sample_reasons"])
    def test_ledger_incomplete_before_reads(self):
        p=v.create("2027-01-01",14,raw(inventory()),now=0)
        with patch.object(v.prior,"preflight") as pre,patch.object(v.prior,"compare") as replay:
            with self.assertRaisesRegex(ValueError,"INCOMPLETE_OR_DUPLICATE"):v.evaluate(p,[])
            pre.assert_not_called();replay.assert_not_called()
    def test_every_slot_preflight_before_replay(self):
        p=v.create("2027-01-01",14,raw(inventory()),now=0)
        ledger=[dict(day=s["day"],path="unused",sha256=str(i)) for i,s in enumerate(p["capture_plan"]["slots"])]
        with patch.object(v.prior,"preflight",side_effect=[str(i) for i in range(24)]+[ValueError("LAST_SLOT_BAD")]) as pre,patch.object(v.prior,"compare") as replay:
            with self.assertRaisesRegex(ValueError,"LAST_SLOT_BAD"):v.evaluate(p,ledger)
            self.assertEqual(pre.call_count,25);replay.assert_not_called()
