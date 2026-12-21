import unittest
from evaluar_reversion_contraria_v1 import candidate,diagnose,audit
from auditar_robustez_familias_intravela import summary

MATCH="DIRECTIONAL_MATCH"
LOSS="DIRECTIONAL_MISMATCH"

def row(minute=600,asset="EURUSD-OTC",movement="OPPOSED",label=MATCH,session="a",groups=("REVERSAL",)):
    return dict(session=session,asset=asset,minute=minute,direction="call",regime="MIXTO",
                labels={"100":label},groups=list(groups),features={"windows":{"30":{"movement":movement}}})

def report(rows,session="a"):
    return dict(status="DEVELOPMENT_PRE_ENTRY_QUOTE_DIAGNOSTIC_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,session=session,
                manifest_sha256=session*64,signals=rows,outcomes=summary(rows))

class Tests(unittest.TestCase):
    def test_rule_does_not_use_outcome(self):
        for label in (MATCH,LOSS,"FLAT","UNVERIFIED"):
            self.assertTrue(candidate(row(label=label)))
        for movement in ("ALIGNED","FLAT","UNAVAILABLE"):
            self.assertFalse(candidate(row(movement=movement)))
        self.assertFalse(candidate(row(groups=("COMPRESSION",))))

    def test_baseline_collision_excludes_even_if_other_not_selected(self):
        rows=[row(),row(asset="AUDUSD-OTC",movement="ALIGNED",label=LOSS),row(minute=660)]
        d,selected,base=diagnose(rows)
        self.assertEqual(d["candidate_all"]["candidates"],2)
        self.assertEqual(d["candidate_unique"]["candidates"],1)
        self.assertEqual(d["excluded_candidate_collisions"]["candidates"],1)
        self.assertEqual(len(base),1)

    def test_flat_kept_and_tiny_sample_never_passes(self):
        r=audit([report([row(label="FLAT"),row(minute=660)])])
        self.assertEqual(r["candidate_unique"]["FLAT"],1)
        self.assertEqual(r["candidate_unique"]["binary_count"],1)
        self.assertEqual(r["descriptive_repeatability"],"NOT_MET")
        self.assertEqual(r["independent_evaluation"],"NOT_PERFORMED")
        self.assertFalse(r["authorizes_trades"])

    def test_empty_capture_not_evidence(self):
        r=audit([report([])])
        self.assertEqual(r["candidate_unique"]["binary_count"],0)
        self.assertIsNone(r["candidate_unique"]["match_fraction"])
        self.assertIn("INSUFFICIENT_SESSIONS",r["reasons"])

    def test_duplicate_or_overlapping_session_windows(self):
        r=report([row()])
        with self.assertRaisesRegex(ValueError,"DUPLICATE_SESSION"):audit([r,r])
        b=report([row(asset="AUDUSD-OTC",session="b",groups=("COMPRESSION",))],"b")
        with self.assertRaisesRegex(ValueError,"OVERLAPPING_SESSION_MINUTES"):audit([r,b])

    def test_report_seal_invalid_or_mismatched_labels(self):
        r=report([row()]);r["outcomes"]["DIRECTIONAL_MATCH"]=0
        with self.assertRaisesRegex(ValueError,"REPORT_TOTAL_MISMATCH"):audit([r])
        r["authorizes_learning"]=True
        with self.assertRaisesRegex(ValueError,"UNSAFE_REPORT"):audit([r])

    def test_blocks_reset_per_session_and_exclude_flats_from_matches(self):
        a=[row(minute=600+i*60,label=MATCH if i<11 else "FLAT") for i in range(20)]
        b=[row(minute=3600+i*60,session="b") for i in range(20)]
        r=audit([report(a),report(b,"b")])
        self.assertEqual(r["complete_blocks"],2)
        self.assertEqual(r["complete_blocks_at_least_12"],1)
        self.assertTrue(any(x.startswith("BLOCK_BELOW_12") for x in r["reasons"]))
