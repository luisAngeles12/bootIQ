import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from almacenar_intravela_v2 import SegmentWriter, verify, verify_sealed_prefix, RAW_UNLINK_RETRY_DELAYS
from esquema_intravela_v2 import normalize

T=1796800000000000000
def row():
    return normalize(json.dumps({"name":"timeSync","msg":T//10**6}),ids={},
                     receive_ns=T,monotonic_ns=1,session="s",sequence=1)

def sharing_error(code=32):
    exc=PermissionError("sharing violation")
    exc.winerror=code
    return exc

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w=SegmentWriter(tmp.name,"s",compression_level=6)
        self.w.append(row())
        self.raw=self.w.path/"segment_000001.jsonl.part"

    def test_transient_sharing_violation(self):
        original=Path.unlink
        calls=[]
        def unlink(path,*args,**kwargs):
            if path==self.raw:
                calls.append(path)
                if len(calls)<=2:
                    raise sharing_error()
            return original(path,*args,**kwargs)
        with patch.object(Path,"unlink",unlink),patch("almacenar_intravela_v2.time.sleep") as sleep:
            self.w.finish(complete=True)
        self.assertEqual(len(calls),3)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],list(RAW_UNLINK_RETRY_DELAYS[:2]))
        self.assertFalse(self.raw.exists())
        self.assertEqual(verify(self.w.path)["records"],1)

    def test_persistent_sharing_violation(self):
        with patch.object(Path,"unlink",side_effect=sharing_error()) as unlink,patch("almacenar_intravela_v2.time.sleep") as sleep:
            with self.assertRaises(PermissionError):
                self.w.finish(complete=True)
        self.assertEqual(unlink.call_count,len(RAW_UNLINK_RETRY_DELAYS)+1)
        self.assertEqual(sleep.call_count,len(RAW_UNLINK_RETRY_DELAYS))
        self.assertTrue(self.raw.exists())
        m=verify_sealed_prefix(self.w.path)
        self.assertEqual(m["capture_state"],"INCOMPLETE")
        self.assertEqual(m["records"],1)
        with self.assertRaises(ValueError):
            verify(self.w.path)

    def test_unrelated_permission_error_no_retry(self):
        with patch.object(Path,"unlink",side_effect=sharing_error(5)) as unlink,patch("almacenar_intravela_v2.time.sleep") as sleep:
            with self.assertRaises(PermissionError):
                self.w.finish(complete=True)
        self.assertEqual(unlink.call_count,1)
        sleep.assert_not_called()
        self.assertTrue(self.raw.exists())
        self.assertEqual(verify_sealed_prefix(self.w.path)["capture_state"],"INCOMPLETE")
