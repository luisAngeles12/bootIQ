import unittest
from unittest.mock import patch
from copy import deepcopy
from normalizar_intravela_v2 import Annotator
from esquema_intravela_v2 import encode
from test_normalizar_intravela_v2 import row, T
from almacenar_intravela_v2 import SegmentWriter, verify, verify_sealed_prefix
from pathlib import Path
from tempfile import TemporaryDirectory

class Tests(unittest.TestCase):
    def test_quality_parity_without_copy(self):
        a,b=Annotator("s",2),Annotator("s",2)
        rows=[row(),row(2),row(3,at=T+10),row(4,at=T+2),row(5,asset=2),row(6)]
        for r in rows:
            expected=a.add(r)
            before=deepcopy(expected)
            with patch("normalizar_intravela_v2.deepcopy",side_effect=AssertionError("copy")):
                b.verify_quality(expected,expected["quality"])
            self.assertEqual(expected,before)
            self.assertEqual(a.report(),b.report())
    def test_writer_preserves_independent_payload(self):
        r=row()
        out=Annotator("s").add(r)
        out["payload"]["candles"]["1"]["close"]=99
        self.assertEqual(r["payload"]["candles"]["1"]["close"],1.15)
    def test_reject_bad_annotation(self):
        r=Annotator("s").add(row())
        r["quality"]["duplicate_in_cache"]=True
        with self.assertRaisesRegex(ValueError,"ANNOTATION_MISMATCH"):
            Annotator("s").verify_quality(r,r["quality"])
    def test_reject_bad_hash(self):
        r=Annotator("s").add(row())
        r["payload"]["value"]=99
        with self.assertRaisesRegex(ValueError,"EVENT_HASH_MISMATCH"):
            Annotator("s").verify_quality(r,r["quality"])
    def test_storage_verification_without_copy(self):
        for complete in (True,False):
            for compression in (None,6):
                with TemporaryDirectory() as tmp:
                    w=SegmentWriter(Path(tmp),"s",max_records=2,compression_level=compression)
                    for i in range(1,5):
                        w.append(row(i))
                    m=w.finish(complete=complete)
                    with patch("normalizar_intravela_v2.deepcopy",side_effect=AssertionError("copy")):
                        self.assertEqual((verify if complete else verify_sealed_prefix)(w.path),m)
