import unittest
from calidad_temporal_intravela_v2 import Quality,NS

def row(i,m=None,e=None,asset="A",**kw):
    m=i*NS if m is None else m
    e=m if e is None else e
    q=dict(event_ns_candidate=e,timestamp_unit_candidate="ns",
           duplicate_in_cache=False,out_of_order=False)
    q.update(kw.pop("quality",{}))
    return dict(session="s",sequence=i+1,monotonic_ns=m,receive_ns=1000*NS+m,
                asset=asset,quality=q,**kw)

class Tests(unittest.TestCase):
    def test_warmup(self):
        q=Quality()
        results=[q.add(row(i)) for i in range(5)]
        self.assertTrue(all(r["status"]=="FLAGGED" for r in results[:4]))
        self.assertEqual(results[4]["status"],"NO_DIAGNOSTIC_FLAG")

    def test_gap_and_recovery(self):
        q=Quality()
        for i in range(5):
            q.add(row(i))
        r=q.add(row(5,m=11*NS))
        self.assertIn("GLOBAL_GAP",r["reasons"])
        self.assertIn("STREAM_GAP",r["reasons"])
        for i in range(6,11):
            r=q.add(row(i,m=(i+6)*NS))
        self.assertEqual(r["status"],"NO_DIAGNOSTIC_FLAG")

    def test_offset(self):
        q=Quality()
        q.add(row(0))
        self.assertIn("RELATIVE_OFFSET",q.add(row(1,m=2*NS,e=1))["reasons"])

    def test_clock_step(self):
        q=Quality()
        q.add(row(0))
        r=row(1)
        r["receive_ns"]+=NS
        self.assertIn("LOCAL_CLOCK_STEP",q.add(r)["reasons"])

    def test_duplicate_and_order(self):
        q=Quality()
        r=q.add(row(0,quality=dict(duplicate_in_cache=True,out_of_order=True)))
        self.assertIn("DUPLICATE",r["reasons"])
        self.assertIn("OUT_OF_ORDER",r["reasons"])

    def test_unresolved(self):
        q=Quality()
        r=q.add(row(0,quality=dict(event_ns_candidate=None,timestamp_unit_candidate=None)))
        self.assertIn("UNRESOLVED_TIMESTAMP",r["reasons"])

    def test_unit_change(self):
        q=Quality()
        q.add(row(0))
        self.assertIn("UNIT_CHANGED",q.add(row(1,quality=dict(timestamp_unit_candidate="ms")))["reasons"])

    def test_causal_order(self):
        q=Quality()
        q.add(row(1))
        with self.assertRaises(ValueError):
            q.add(row(0))

    def test_session_isolation(self):
        q=Quality()
        q.add(row(0))
        r=row(1)
        r["session"]="other"
        with self.assertRaises(ValueError):
            q.add(r)

    def test_global_gap_resets_other_stream(self):
        q=Quality()
        for i in range(5):
            q.add(row(2*i,asset="A"))
            q.add(row(2*i+1,asset="B"))
        q.add(row(10,m=20*NS,asset="A"))
        r=q.add(row(11,m=20*NS,asset="B"))
        self.assertEqual(r["status"],"FLAGGED")
        self.assertIn("WARMUP_OR_RECOVERY",r["reasons"])
