import unittest
from copy import deepcopy
from auditar_robustez_familias_intravela import aggregate,summary,blocks_by_unique_minute
from comparar_familias_intravela_desarrollo import FAMILIES,LABELS,REPLAY_BUDGETS_MS

def signal(i,asset="A",label="DIRECTIONAL_MATCH",direction="call"):
    return dict(detector="BASE",asset=asset,minute=i*60,direction=direction,regime="RANGO",
                entry_sequence=i,labels={str(b):label for b in REPLAY_BUDGETS_MS},session="a")

def report(rows,session="a",start=1,last=100):
    w={}
    for size,names in FAMILIES.items():
        s=rows if size==24 else []
        w[str(size)]=dict(coverage={"evaluated":100},signals=s,detectors={
            n:{str(b):summary([v for v in s if v["detector"]==n],str(b)) for b in REPLAY_BUDGETS_MS} for n in names})
    return dict(status="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY",session=session,manifest_sha256=session,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                market_event_span_ns=[start*60_000_000_000,last*60_000_000_000],windows=w)

class Tests(unittest.TestCase):
    def test_full_and_partial_blocks_keep_all_labels(self):
        s=[signal(i) for i in range(1,22)]
        s[-1]=signal(21,label="UNVERIFIED")
        r=blocks_by_unique_minute(s)
        self.assertEqual(r["complete_blocks"],1)
        self.assertEqual(r["blocks"][0]["candidates"],20)
        self.assertFalse(r["blocks"][1]["complete"])
        self.assertEqual(r["blocks"][1]["UNVERIFIED"],1)

    def test_collision_excludes_all_not_winner(self):
        s=[signal(1),signal(1,"B","DIRECTIONAL_MISMATCH"),signal(2)]
        r=blocks_by_unique_minute(s)
        self.assertEqual(r["collision_candidates"],2)
        self.assertEqual(r["unique_minute_outcomes"]["candidates"],1)
        self.assertEqual(r["collision_outcomes"]["DIRECTIONAL_MISMATCH"],1)

    def test_no_binary_result(self):
        r=summary([signal(1,label="FLAT")])
        self.assertIsNone(r["match_fraction"])
        self.assertIsNone(r["wilson_95_descriptive"])

    def test_budget_and_zero_session_are_visible(self):
        s=signal(1);s["labels"]["100"]="DIRECTIONAL_MISMATCH"
        r=aggregate([report([s]),report([],session="b",start=101,last=200)])
        d=r["windows"]["24"]["detectors"]["BASE"]
        self.assertEqual(d["budget_sensitive_candidates"],1)
        self.assertEqual(d["all_outcomes"]["DIRECTIONAL_MISMATCH"],1)
        self.assertEqual(d["by_session"]["b"]["candidates"],0)
        self.assertEqual(d["by_budget"]["0"]["DIRECTIONAL_MATCH"],1)
        self.assertFalse(r["authorizes_trades"])

    def test_duplicate_signal_rejected(self):
        with self.assertRaisesRegex(ValueError,"DUPLICATE_SIGNAL"):
            aggregate([report([signal(1),signal(1)])])

    def test_total_mismatch_rejected(self):
        r=report([signal(1)])
        r["windows"]["24"]["detectors"]["BASE"]["100"]["candidates"]=2
        with self.assertRaisesRegex(ValueError,"SIGNAL_TOTAL_MISMATCH"):
            aggregate([r])

    def test_duplicate_and_overlap_rejected(self):
        r=report([])
        with self.assertRaisesRegex(ValueError,"DUPLICATE_SESSION"):
            aggregate([r,deepcopy(r)])
        with self.assertRaisesRegex(ValueError,"OVERLAPPING"):
            aggregate([r,report([],session="b",start=100,last=200)])

    def test_unsafe_rejected(self):
        r=report([]);r["authorizes_learning"]=True
        with self.assertRaisesRegex(ValueError,"UNSAFE_REPORT"):
            aggregate([r])
