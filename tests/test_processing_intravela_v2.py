"""Processing milestones are diagnostic, not execution timestamps."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from esquema_intravela_v2 import normalize
from almacenar_intravela_v2 import SegmentWriter, verify, open_segment
from normalizar_intravela_v2 import Annotator
from recibir_intravela_v2 import Receiver

T=1796800000000000000
RAW=json.dumps({"name":"timeSync","msg":T//10**6})

def row():
    return normalize(RAW,ids={},receive_ns=T,monotonic_ns=10,session="s",sequence=1)

class Tests(unittest.TestCase):
    def test_legacy_storage(self):
        with tempfile.TemporaryDirectory() as root:
            w=SegmentWriter(root,"s")
            w.append(row())
            w.finish(complete=True)
            self.assertEqual(verify(w.path)["records"],1)

    def test_processing_validation(self):
        for p in (None,{},{"dequeued_ns":9,"normalized_ns":20},
                  {"dequeued_ns":12,"normalized_ns":11},
                  {"dequeued_ns":True,"normalized_ns":20},
                  {"dequeued_ns":10,"normalized_ns":20.0},
                  {"dequeued_ns":10,"normalized_ns":20,"extra":1}):
            with self.subTest(p=p):
                r=row()
                r["processing"]=p
                with self.assertRaisesRegex(ValueError,"INVALID_PROCESSING_ORDER"):
                    Annotator("s").add(r)

    def test_equal_ticks_allowed(self):
        r=row()
        r["processing"]=dict(dequeued_ns=10,normalized_ns=10)
        a=Annotator("s").add(r)
        self.assertEqual(a["processing"],r["processing"])
        self.assertEqual(a["event_sha256"],r["event_sha256"])

    def test_capture_persists_milestones(self):
        with tempfile.TemporaryDirectory() as root:
            w=SegmentWriter(root,"s",compression_level=6)
            r=Receiver(w,{})
            with patch("recibir_intravela_v2.time.time_ns",return_value=T):
                r.offer(RAW)
                r.offer('{"name":"profile","msg":{}}')
            report=r.finish(complete=True)
            self.assertEqual((report["accepted"],report["ignored"],report["written"]),(2,1,1))
            m=verify(w.path)
            with open_segment(w.path/m["segments"][0]["file"],"rt") as f:
                saved=json.loads(f.readline())
            p=saved["processing"]
            self.assertLessEqual(saved["monotonic_ns"],p["dequeued_ns"])
            self.assertLessEqual(p["dequeued_ns"],p["normalized_ns"])
            self.assertFalse(m["authorizes_trades"])
            self.assertFalse(m["authorizes_learning"])

if __name__=="__main__":
    unittest.main()
