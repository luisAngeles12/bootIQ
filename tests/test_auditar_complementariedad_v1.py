import unittest
from auditar_complementariedad_v1 import combine,analyze,stats,REV,ACC,NAMES
from auditar_robustez_familias_intravela import summary
from evaluar_reversion_contraria_v1 import unique_minutes

MATCH="DIRECTIONAL_MATCH"
LOSS="DIRECTIONAL_MISMATCH"

def row(t=600,asset="EURUSD-OTC",direction="call",label=MATCH,session="a"):
    return dict(minute=t,asset=asset,direction=direction,labels={"100":label},session=session)

def triple(rev=None,acc=None,session="a",start=600,end=1800):
    rev=[] if rev is None else rev
    acc=[] if acc is None else acc
    common=dict(authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,session=session,manifest_sha256=session*64)
    rr=[dict(r,regime="MIXTO",groups=r.get("groups",["REVERSAL"]),features={"windows":{"30":{"movement":r.get("movement","OPPOSED")}}}) for r in rev]
    aa=[dict(r,detector=ACC) for r in acc]
    return (dict(common,status="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY",market_event_span_ns=[start*10**9,end*10**9],windows={"24":{"coverage":{"evaluated":100}}}),
            dict(common,status="DEVELOPMENT_PRE_ENTRY_QUOTE_DIAGNOSTIC_ONLY",signals=rr,outcomes=summary(rr)),
            dict(common,status="DEVELOPMENT_RECEIPT_PREFIX_ONLY",evaluated=95,signals=aa,
                 results={n:dict(outcomes=summary([r for r in aa if r["detector"]==n]),
                                 unique_minute=summary(unique_minutes([r for r in aa if r["detector"]==n])[0])) for n in NAMES}))

class Tests(unittest.TestCase):
    def test_same_asset_direction_dedup(self):
        out,exc,shared=combine([row()],[row()])
        self.assertEqual(len(out),1)
        self.assertEqual(set(out[0]["hypotheses"]),{REV,ACC})
        self.assertEqual(shared["same_direction_deduplicated_minutes"],1)
        self.assertFalse(exc)
    def test_conflicts_veto_without_outcome_selection(self):
        for label in (MATCH,LOSS,"FLAT","UNVERIFIED"):
            out,exc,_=combine([row(label=label)],[row(direction="put",label=label)])
            self.assertFalse(out)
            self.assertEqual(exc["opposed_direction_minutes"],1)
        out,exc,_=combine([row()],[row(asset="GBPUSD-OTC",label=LOSS)])
        self.assertFalse(out)
        self.assertEqual(exc["different_asset_minutes"],1)
    def test_inconsistent_label_and_duplicate_reject(self):
        with self.assertRaisesRegex(ValueError,"INCONSISTENT_SHARED_LABEL"):combine([row()],[row(label=LOSS)])
        with self.assertRaisesRegex(ValueError,"SOURCE_COLLISIONS"):combine([row(),row()],[])
    def test_preserve_reversal_baseline_collision(self):
        rev=[row(),dict(row(asset="AUDUSD-OTC"),movement="ALIGNED"),row(t=660)]
        r=analyze([triple(rev,[row(t=720)])])
        self.assertEqual(r["union"]["outcomes"]["candidates"],2)
        self.assertEqual(r["maximum_union_coverage"],.02)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["independent"])
    def test_flat_conservative_pnl(self):
        r=stats([row(),row(t=660,label="FLAT"),row(t=720,label="UNVERIFIED")],100)
        self.assertEqual(r["conservative_fraction"],1/3)
        self.assertEqual(r["hypothetical_unit_pnl"]["0.75"],-1.25)
    def test_mismatched_manifest_seals_or_coverage(self):
        t=triple()
        t[2]["manifest_sha256"]="b"*64
        with self.assertRaisesRegex(ValueError,"SOURCE_IDENTITY_MISMATCH"):analyze([t])
        t=triple();t[2]["authorizes_trades"]=True
        with self.assertRaisesRegex(ValueError,"UNSAFE_REPORT"):analyze([t])
        t=triple();t[2]["evaluated"]=101
        with self.assertRaisesRegex(ValueError,"INVALID_COVERAGE"):analyze([t])
    def test_reject_outside_span_or_duplicate_or_total_mismatch(self):
        with self.assertRaisesRegex(ValueError,"INVALID_APPROACH_SIGNAL"):analyze([triple(acc=[row(t=1860)])])
        with self.assertRaisesRegex(ValueError,"DUPLICATE_APPROACH_WINDOW"):analyze([triple(acc=[row(),row()])])
        t=triple(acc=[row()]);t[2]["results"][ACC]["outcomes"]["DIRECTIONAL_MATCH"]=0
        with self.assertRaisesRegex(ValueError,"APPROACH_TOTAL_MISMATCH"):analyze([t])
    def test_no_overlap_even_without_signals(self):
        with self.assertRaisesRegex(ValueError,"OVERLAPPING_SESSION_SPANS"):
            analyze([triple(),triple(session="b",start=1800,end=2400)])
    def test_blocks_and_cap(self):
        t=triple([row(t=600+i*60) for i in range(20)],[],end=2400)
        r=analyze([t]);self.assertEqual(r["union"]["complete_blocks"],1)
        self.assertEqual(r["union"]["blocks_at_least_12"],1)
        self.assertEqual(r["union"]["coverage"],.2)
        self.assertFalse(r["authorizes_trades"])
