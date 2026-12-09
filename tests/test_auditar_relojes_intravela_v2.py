import unittest
import tempfile
import json
from pathlib import Path
from almacenar_intravela_v2 import SegmentWriter
from esquema_intravela_v2 import normalize
from auditar_relojes_intravela_v2 import analyze,summarize,audit

NS=10**9

def row(m,e,w=None,asset="A",unit="ns"):
    return dict(asset=asset,monotonic_ns=m*NS,
                receive_ns=(m if w is None else w)*NS,
                quality=dict(event_ns_candidate=None if e is None else e*NS,
                             timestamp_unit_candidate=unit))

class Tests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(analyze([]),{})
        self.assertIsNone(summarize([])["p95"])

    def test_constant_offset(self):
        r=analyze([row(0,100),row(1,101),row(2,102)])["A"]
        self.assertEqual(r["final_relative_offset_seconds"],0)
        self.assertEqual(r["relative_offset_seconds"]["max"],0)

    def test_accumulation(self):
        r=analyze([row(0,100),row(8,101),row(9,102)])["A"]
        self.assertEqual(r["final_relative_offset_seconds"],7)
        self.assertEqual(r["gaps"],1)
        self.assertEqual(r["recovered_before_next_gap"],0)

    def test_recovery(self):
        r=analyze([row(0,100),row(8,101),row(9,109)])["A"]
        self.assertEqual(r["recovered_before_next_gap"],1)
        self.assertEqual(r["gap_details"][0]["records_to_recovery"],1)
        self.assertEqual(r["gap_details"][0]["relative_jump_seconds"],7)

    def test_next_gap_boundary(self):
        r=analyze([row(0,100),row(8,101),row(16,116)])["A"]
        self.assertEqual(r["gaps"],2)
        self.assertFalse(r["gap_details"][0]["recovery_observed"])

    def test_wall_change(self):
        r=analyze([row(0,100,1000),row(1,101,1003)])["A"]
        self.assertEqual(r["wall_minus_monotonic_change_seconds"]["max"],2)
        self.assertEqual(r["final_relative_offset_seconds"],0)

    def test_stream_isolation(self):
        r=analyze([row(0,100),row(1,500,asset="B"),row(2,102)])
        self.assertEqual(r["A"]["records"],2)
        self.assertEqual(r["B"]["final_relative_offset_seconds"],0)

    def test_invalid_units(self):
        r=analyze([row(0,100),row(1,None),row(2,102,unit="ms"),row(8,108)])["A"]
        self.assertEqual(r["unresolved_or_unit_change"],2)
        self.assertEqual(r["gaps"],0)
        self.assertEqual(r["relative_offset_seconds"]["n"],2)

    def test_regression(self):
        with self.assertRaisesRegex(ValueError,"MONOTONIC_REGRESSION"):
            analyze([row(2,100),row(1,101)])

    def test_real_storage_interface(self):
        with tempfile.TemporaryDirectory() as root:
            w=SegmentWriter(root,"s")
            t=1796800000000000000
            for i in range(3):
                w.append(normalize(json.dumps({"name":"timeSync","msg":t//1000000+i*1000}),
                    ids={},receive_ns=t+i*NS,monotonic_ns=i*NS,session="s",sequence=i+1))
            w.finish(complete=True)
            r=audit(Path(root)/"s")
            self.assertEqual(r["groups"]["timeSync"]["records"],3)
            self.assertEqual(r["groups"]["timeSync"]["final_relative_offset_seconds"],0)
            self.assertFalse(r["authorizes_trades"])
            self.assertFalse(r["authorizes_learning"])
