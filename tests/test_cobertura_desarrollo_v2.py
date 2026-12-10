import unittest
from cobertura_desarrollo_v2 import ASSETS, NS, measure, summarize
from esquema_intravela_v2 import SIZES
from plan_captura_desarrollo_v2 import Plan

class Tests(unittest.TestCase):
    def setUp(self):
        self.plan=Plan()
        self.start=self.plan.start*NS

    def rows(self, minutes=15, missing=None, flagged=False):
        seq=0
        for second in range(minutes*60):
            t=self.start+second*NS
            for asset in (*ASSETS,None):
                if missing is not None and asset==missing:
                    continue
                seq+=1
                yield dict(session="synthetic",sequence=seq,receive_ns=t,
                    monotonic_ns=second*NS,asset=asset,
                    channel="timeSync" if asset is None else "candles-generated",
                    payload={} if asset is None else {"candles":{str(s):{} for s in SIZES}},
                    quality=dict(event_ns_candidate=t,timestamp_unit_candidate="ns",
                        duplicate_in_cache=flagged,out_of_order=False))

    def test_complete(self):
        r=measure(self.rows(),self.plan,0)
        self.assertTrue(r["sufficient"])
        self.assertEqual(r["raw_complete_minutes"],15)
        self.assertEqual(r["quality_complete_minutes"],15)
        self.assertEqual(len(r["streams"]),31)
        self.assertEqual(r["streams"]["timeSync"]["max_internal_gap_ns"],NS)

    def test_raw_threshold(self):
        self.assertTrue(measure(self.rows(12),self.plan,0)["sufficient"])
        self.assertFalse(measure(self.rows(11),self.plan,0)["sufficient"])

    def test_missing_asset(self):
        r=measure(self.rows(missing=ASSETS[0]),self.plan,0)
        self.assertEqual(r["raw_complete_minutes"],0)
        self.assertIsNone(r["streams"][ASSETS[0]+":1"]["initial_gap_ns"])

    def test_flagged_not_quality(self):
        r=measure(self.rows(flagged=True),self.plan,0)
        self.assertEqual(r["raw_complete_minutes"],15)
        self.assertEqual(r["quality_complete_minutes"],0)
        self.assertFalse(r["sufficient"])

    def test_boundary(self):
        row=next(self.rows())
        row["receive_ns"]=self.start+900*NS
        with self.assertRaisesRegex(ValueError,"RECEIPT_OUTSIDE_BLOCK"):
            measure([row],self.plan,0)

    def test_empty(self):
        self.assertFalse(measure([],self.plan,0)["sufficient"])

    def test_missing_days(self):
        r=summarize([],self.plan)
        self.assertEqual(r["missing_blocks"],1920)
        self.assertFalse(r["proposed_threshold_met"])

    def test_horizon_threshold(self):
        blocks=[dict(index=i,sufficient=True) for i in range(1536)]
        r=summarize(blocks,self.plan)
        self.assertTrue(r["proposed_threshold_met"])
        self.assertEqual(r["sufficient_days"],16)
        self.assertFalse(r["coverage_certified"])
        self.assertFalse(r["authorizes_collection"])
        self.assertFalse(summarize(blocks[:-1],self.plan)["proposed_threshold_met"])

    def test_duplicate_block(self):
        b=dict(index=0,sufficient=True)
        with self.assertRaisesRegex(ValueError,"DUPLICATE_BLOCK"):
            summarize([b,b],self.plan)

if __name__=="__main__":
    unittest.main()
