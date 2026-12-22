import unittest
from auditar_falsa_ruptura_recepcion_v1 import BUDGETS, geometry, summarize, unique_minutes


def row(minute, status="CONTEXT_IDENTICAL", regime="MIXTO", label="DIRECTIONAL_MATCH"):
    return dict(minute=minute,regime=regime,receipt_status=status,
                labels={str(b):label for b in BUDGETS},offset_ms={str(b):b for b in BUDGETS},
                geometry={"sweep":.5,"room":2.0,"distance":.5,"recovery":1.0})


class Tests(unittest.TestCase):
    def test_collision_before_gate(self):
        r=summarize([row(60),row(60,"CONTEXT_INCOMPLETE","RANGO"),row(120)])
        self.assertEqual(r["collision_candidates"],2)
        self.assertEqual(r["cohorts"]["MIXTO_strict_receipt"]["outcomes"]["100"]["candidates"],1)
        self.assertEqual(r["cohorts"]["RANGO_normalized"]["outcomes"]["100"]["candidates"],0)

    def test_receipt_not_outcome_gate(self):
        r=summarize([row(60,"CONTEXT_INCOMPLETE"),row(120,label="DIRECTIONAL_MISMATCH")])
        self.assertEqual(r["cohorts"]["MIXTO_normalized"]["outcomes"]["100"]["fraction"],.5)
        self.assertEqual(r["cohorts"]["MIXTO_strict_receipt"]["outcomes"]["100"]["fraction"],0)

    def test_latency_preserves_denominator(self):
        s=row(60);s["labels"]["5000"]="UNVERIFIED"
        r=summarize([s])["cohorts"]["MIXTO_strict_receipt"]["outcomes"]
        self.assertEqual(r["100"]["fraction"],1)
        self.assertEqual(r["5000"]["fraction"],0)
        self.assertEqual(r["5000"]["candidates"],1)

    def test_block_chronology(self):
        rows=[row(x*60,label="DIRECTIONAL_MATCH" if x<20 else "FLAT") for x in range(21)]
        blocks=summarize(rows[::-1])["cohorts"]["MIXTO_strict_receipt"]["blocks"]
        self.assertEqual([b["candidates"] for b in blocks],[20,1])
        self.assertEqual([b["DIRECTIONAL_MATCH"] for b in blocks],[20,0])

    def test_geometry_mirror(self):
        prior=[dict(low=10,high=12,open=11,close=11) for _ in range(22)]
        pen=dict(low=9,high=11,open=10,close=9.5)
        confirm=dict(low=9.5,high=11.5,open=10,close=11)
        a=geometry(prior+[pen,confirm],"call")
        def mirror(r):return dict(low=30-r["high"],high=30-r["low"],open=30-r["open"],close=30-r["close"])
        self.assertEqual(a,geometry(list(map(mirror,prior+[pen,confirm])),"put"))
        self.assertEqual(a,dict(sweep=.5,room=.5,distance=.5,recovery=.75))

    def test_empty_not_evidence(self):
        r=summarize([])["cohorts"]["MIXTO_strict_receipt"]
        self.assertIsNone(r["outcomes"]["100"]["fraction"])
        self.assertEqual(r["blocks"],[])
        self.assertIsNone(r["geometry_medians"]["sweep"])

if __name__=="__main__":
    unittest.main()
