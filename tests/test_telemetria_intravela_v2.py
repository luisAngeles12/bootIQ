import json
import tempfile
import unittest
from unittest.mock import patch
from almacenar_intravela_v2 import SegmentWriter,verify
from recibir_intravela_v2 import Receiver
from telemetria_intravela_v2 import Timing

class Tests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(Timing().report(),{})

    def test_summary(self):
        t=Timing()
        t.observe("x",0,1000000)
        t.observe("x",0,3000000)
        r=t.report()["x"]
        self.assertEqual((r["count"],r["mean_ms"],r["max_ms"]),(2,2,3))
        self.assertEqual(sum(r["bucket_counts"]),2)

    def test_boundary(self):
        t=Timing()
        t.observe("x",0,100000)
        t.observe("x",0,100001)
        self.assertEqual(t.report()["x"]["bucket_counts"][:2],[1,1])

    def test_slow_bound(self):
        t=Timing()
        for i in range(140):
            t.observe("x",0,2000000000,i)
        r=t.report()["x"]
        self.assertEqual(r["slow_count"],140)
        self.assertEqual(len(r["slow_samples"]),128)
        self.assertTrue(r["slow_samples_truncated"])

    def test_entry_gap(self):
        t=Timing()
        t.entry(100)
        t.entry(1000000100)
        self.assertEqual(t.report()["callback_entry_gap"]["max_ms"],1000)

    def test_regression(self):
        with self.assertRaisesRegex(ValueError,"TIMING_REGRESSION"):
            Timing().observe("x",2,1)

    def test_separate_metrics(self):
        t=Timing()
        t.observe("x",0,0)
        t.observe("y",0,20000000000)
        r=t.report()
        self.assertEqual(r["x"]["bucket_counts"][0],1)
        self.assertEqual(r["y"]["bucket_counts"][-1],1)

    def test_consumer_integration(self):
        with tempfile.TemporaryDirectory() as root:
            w=SegmentWriter(root,"s")
            r=Receiver(w,{})
            with patch("recibir_intravela_v2.time.time_ns",return_value=1796800000000000000):
                r.offer(json.dumps({"name":"timeSync","msg":1796800000000}))
                r.offer('{"name":"ignored"}')
            out=r.finish(complete=True)
            self.assertEqual(verify(w.path)["records"],1)
            self.assertEqual(out["timing"]["queue_wait"]["count"],2)
            self.assertEqual(out["timing"]["normalize"]["count"],2)
            self.assertEqual(out["timing"]["writer_append"]["count"],1)
            self.assertEqual(out["timing"]["writer_finish"]["count"],1)
