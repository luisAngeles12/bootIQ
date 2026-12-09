import json
import tempfile
import unittest
from pathlib import Path
from almacenar_intravela_v2 import SegmentWriter
from esquema_intravela_v2 import normalize
from ventanas_calidad_intravela_v2 import Windows,audit,WINDOWS
from calidad_temporal_intravela_v2 import NS

def row(i,t,asset="A",flag=False):
    return dict(session="s",sequence=i+1,monotonic_ns=t*NS,receive_ns=(1000+t)*NS,
                asset=asset,quality=dict(event_ns_candidate=t*NS,timestamp_unit_candidate="ns",
                                        duplicate_in_cache=flag,out_of_order=False))

class Tests(unittest.TestCase):
    def test_initial_history(self):
        r=Windows().add(row(0,0))
        self.assertTrue(all(v=="INSUFFICIENT_HISTORY" for v in r["windows"].values()))

    def test_closed_boundary(self):
        e=Windows()
        for i in range(9):
            r=e.add(row(i,i))
        self.assertEqual(r["windows"]["5"],"FLAGGED_CONTEXT")
        self.assertEqual(e.add(row(9,9))["windows"]["5"],"NO_DIAGNOSTIC_FLAG")

    def test_long_window_requires_history(self):
        e=Windows()
        for i in range(20):
            r=e.add(row(i,i))
        self.assertEqual(r["windows"]["10"],"NO_DIAGNOSTIC_FLAG")
        self.assertEqual(r["windows"]["30"],"INSUFFICIENT_HISTORY")

    def test_flag_propagation(self):
        e=Windows()
        for i in range(21):
            r=e.add(row(i,i,flag=i==20))
        self.assertEqual(r["windows"]["5"],"FLAGGED_CONTEXT")
        for i in range(21,30):
            r=e.add(row(i,i))
            # Recovery records 21..24 remain flagged; 24 is still in [24,29].
            self.assertEqual(r["windows"]["5"],"FLAGGED_CONTEXT")
        r=e.add(row(30,30))
        self.assertEqual(r["windows"]["5"],"NO_DIAGNOSTIC_FLAG")
        self.assertEqual(r["windows"]["15"],"FLAGGED_CONTEXT")
        for i in range(31,40):
            r=e.add(row(i,i))
            self.assertEqual(r["windows"]["15"],"FLAGGED_CONTEXT")
        self.assertEqual(e.add(row(40,40))["windows"]["15"],"NO_DIAGNOSTIC_FLAG")

    def test_global_gap(self):
        e=Windows()
        for i in range(20):
            e.add(row(i,i//2,asset="A" if i%2==0 else "B"))
        e.add(row(20,20))
        r=e.add(row(21,20,asset="B"))
        self.assertEqual(r["windows"]["5"],"FLAGGED_CONTEXT")

    def test_global_fault_cross_stream(self):
        e=Windows()
        for i in range(24):
            e.add(row(i,i//2,asset="A" if i%2==0 else "B"))
        a=row(24,12)
        a["receive_ns"]+=NS
        e.add(a)
        b=row(25,12,asset="B")
        b["receive_ns"]+=NS
        self.assertEqual(e.add(b)["windows"]["5"],"FLAGGED_CONTEXT")

    def test_session_isolation(self):
        e=Windows()
        e.add(row(0,0))
        r=row(1,1)
        r["session"]="other"
        with self.assertRaises(ValueError):
            e.add(r)

    def test_future_does_not_mutate_past(self):
        e=Windows()
        for i in range(10):
            r=e.add(row(i,i))
        previous=dict(r["windows"])
        e.add(row(10,10,flag=True))
        self.assertEqual(r["windows"],previous)

    def test_verified_compressed_audit(self):
        with tempfile.TemporaryDirectory() as root:
            writer=SegmentWriter(root,"s",compression_level=6,max_records=4)
            t=1796800000000000000
            for i in range(15):
                writer.append(normalize(json.dumps({"name":"timeSync","msg":t//10**6+i*1000}),
                    ids={},receive_ns=t+i*NS,monotonic_ns=i*NS,session="s",sequence=i+1))
            writer.finish(complete=True)
            r=audit(Path(root)/"s")
            self.assertEqual(r["records"],15)
            self.assertEqual(set(r["windows"]),{str(w) for w in WINDOWS})
            for v in r["windows"].values():
                self.assertEqual(v["records"],v["flagged"]+v["insufficient"]+v["unflagged"])
            self.assertEqual(r["windows"]["5"]["unflagged"],6)
            self.assertFalse(r["authorizes_learning"])
