import unittest
import tempfile
import json
from pathlib import Path
from almacenar_intravela_v2 import SegmentWriter
from esquema_intravela_v2 import normalize
from auditar_continuidad_intravela_v2 import intervals,audit

class Tests(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(intervals([])["max_seconds"])

    def test_single(self):
        self.assertEqual(intervals([10])["intervals"],0)

    def test_gaps(self):
        r=intervals([0,10**9,7*10**9,18*10**9])
        self.assertEqual(r["p50_seconds"],6)
        self.assertEqual(r["p95_seconds"],11)
        self.assertEqual((r["over_1s"],r["over_5s"],r["over_10s"]),(2,2,1))

    def test_regression(self):
        with self.assertRaises(ValueError):
            intervals([2,1])

    def test_complete(self):
        with tempfile.TemporaryDirectory() as d:
            w=SegmentWriter(d,"s",max_records=1)
            t=1796800000000000000
            for i in range(3):
                w.append(normalize(json.dumps({"name":"timeSync","msg":t//10**6}),
                    ids={},receive_ns=t-i,monotonic_ns=i*10**9,session="s",sequence=i+1))
            w.finish(complete=True)
            r=audit(Path(d)/"s")
            self.assertEqual(r["wall_regressions"],2)
            self.assertEqual(r["groups"]["timeSync"]["span_seconds"],2)
            self.assertFalse(r["authorizes_trades"])

    def test_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            w=SegmentWriter(d,"s")
            w.finish()
            with self.assertRaises(ValueError):
                audit(Path(d)/"s")
