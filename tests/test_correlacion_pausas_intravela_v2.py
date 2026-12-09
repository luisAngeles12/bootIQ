import unittest
from correlacion_pausas_intravela_v2 import correlate

NS=10**9

def row(t,seq,asset="A",event=None,unit="ns"):
    return dict(monotonic_ns=t*NS,sequence=seq,asset=asset,
                quality=dict(event_ns_candidate=None if event is None else event*NS,
                             timestamp_unit_candidate=unit))

class Tests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(correlate([])["pauses"],0)

    def test_threshold_strict(self):
        self.assertEqual(correlate([row(0,1),row(5,2)])["pauses"],0)

    def test_global_gap(self):
        r=correlate([row(0,1,event=10),row(8,2,event=12)])
        self.assertEqual(r["total_pause_seconds"],8)
        self.assertEqual(r["details"][0]["streams"]["A"]["receipt_minus_server_seconds"],6)

    def test_multiple_streams(self):
        r=correlate([row(0,1),row(1,2,None),row(9,3),row(10,4,None)])
        self.assertEqual(r["all_observed_streams_bracketed"],1)
        self.assertEqual(r["details"][0]["bracketed_streams"],2)

    def test_missing_bracket(self):
        r=correlate([row(0,1),row(8,2,None)])
        self.assertEqual(r["details"][0]["streams"],{"A":None,"timeSync":None})

    def test_unknown_timestamp(self):
        r=correlate([row(0,1),row(8,2,event=12)])
        self.assertIsNone(r["details"][0]["streams"]["A"]["server_gap_seconds"])

    def test_incompatible_units(self):
        r=correlate([row(0,1,event=10),row(8,2,event=12,unit="ms")])
        self.assertIsNone(r["details"][0]["streams"]["A"]["server_gap_seconds"])

    def test_equal_receipt_timestamps(self):
        r=correlate([row(0,1),row(0,2),row(8,3)])
        self.assertEqual(r["pauses"],1)
        self.assertEqual(r["details"][0]["streams"]["A"]["before_sequence"],2)

    def test_regression(self):
        with self.assertRaisesRegex(ValueError,"MONOTONIC_REGRESSION"):
            correlate([row(2,1),row(1,2)])

    def test_invalid_threshold(self):
        for t in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                correlate([],t)

    def test_multiple_pauses(self):
        r=correlate([row(0,1),row(6,2),row(7,3),row(18,4)])
        self.assertEqual(r["pauses"],2)
        self.assertEqual(r["total_pause_seconds"],17)
        self.assertEqual(r["details"][1]["start_offset_seconds"],7)
