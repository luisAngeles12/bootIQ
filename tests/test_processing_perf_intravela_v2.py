"""Separate clock domains; no cross-clock arithmetic."""
import json
import tempfile
import unittest
from unittest.mock import patch
from esquema_intravela_v2 import normalize
from normalizar_intravela_v2 import Annotator
from almacenar_intravela_v2 import SegmentWriter, verify, open_segment
from recibir_intravela_v2 import Receiver
from auditar_procesamiento_intravela_v2 import summarize, audit

T=1796800000000000000
RAW=json.dumps({"name":"timeSync","msg":T//10**6})

def row():
    return normalize(RAW,ids={},receive_ns=T,monotonic_ns=1000000000000,session="s",sequence=1)

class Tests(unittest.TestCase):
    def test_independent_domains(self):
        r=row()
        r["processing"]=dict(dequeued_ns=r["monotonic_ns"],normalized_ns=r["monotonic_ns"])
        r["processing_perf"]=dict(received_ns=100,dequeued_ns=200,normalized_ns=600)
        Annotator("s").add(r)
        self.assertAlmostEqual(summarize([r],high_resolution=True)["total"]["receipt_to_normalized"]["max_ms"],0.0005)
        self.assertEqual(summarize([r])["total"]["receipt_to_normalized"]["max_ms"],0)

    def test_no_fallback(self):
        r=row()
        r["processing"]=dict(dequeued_ns=r["monotonic_ns"],normalized_ns=r["monotonic_ns"])
        out=summarize([r],high_resolution=True)["total"]
        self.assertEqual(out["missing_processing"],1)
        self.assertIsNone(out["receipt_to_normalized"])

    def test_bad_perf(self):
        for p in (None,{},dict(received_ns=-1,dequeued_ns=2,normalized_ns=3),
                  dict(received_ns=3,dequeued_ns=2,normalized_ns=4),
                  dict(received_ns=1,dequeued_ns=3,normalized_ns=2),
                  dict(received_ns=True,dequeued_ns=2,normalized_ns=3)):
            with self.subTest(p=p):
                r=row()
                r["processing_perf"]=p
                with self.assertRaisesRegex(ValueError,"INVALID_PROCESSING_PERF_ORDER"):
                    Annotator("s").add(r)
                with self.assertRaises(ValueError):
                    summarize([r],high_resolution=True)

    def test_receiver_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            w=SegmentWriter(root,"s",compression_level=6)
            r=Receiver(w,{})
            with patch("recibir_intravela_v2.time.time_ns",return_value=T):
                r.offer(RAW)
            r.finish(complete=True)
            m=verify(w.path)
            with open_segment(w.path/m["segments"][0]["file"],"rt") as f:
                saved=json.loads(f.readline())
            p=saved["processing_perf"]
            self.assertLessEqual(p["received_ns"],p["dequeued_ns"])
            self.assertLessEqual(p["dequeued_ns"],p["normalized_ns"])
            result=audit(w.path,high_resolution=True)
            self.assertEqual(result["clock"],"perf_counter_ns")
            self.assertEqual(result["total"]["instrumented"],1)
            self.assertFalse(result["authorizes_trades"])

if __name__=="__main__":
    unittest.main()
