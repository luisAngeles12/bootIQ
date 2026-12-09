import unittest
import json
from copy import deepcopy
from esquema_intravela_v2 import normalize, encode, MIN_RECEIVE_NS
from normalizar_intravela_v2 import Annotator, timestamp

T=1796800000000000000
IDS={"1":"AUDUSD-OTC","2":"EURUSD-OTC"}

def row(seq=1,at=T,price=1.2,asset=1,session="s",recv=T,mono=None):
    raw=json.dumps({"name":"candles-generated","msg":{"active_id":asset,
        "at":at,"bid":1.1,"ask":1.3,"value":price,
        "candles":{"1":{"from":1796800000,"close":1.15},"60":{"from":1796799960},"300":{"from":1796799900}}}})
    return normalize(raw,ids=IDS,receive_ns=recv,monotonic_ns=seq if mono is None else mono,session=session,sequence=seq)

class Tests(unittest.TestCase):
    def test_units(self):
        for unit,factor in (("s",10**9),("ms",10**6),("us",10**3),("ns",1)):
            self.assertEqual(timestamp(T//factor,T),(unit,T))

    def test_unresolved(self):
        for raw in (0,-1,True,1.2,123,"123"):
            self.assertEqual(timestamp(raw,T),(None,None))

    def test_preserve_candle(self):
        r=row()
        self.assertEqual(r["payload"]["candles"]["1"]["close"],1.15)
        self.assertEqual(set(r["payload"]["candles"]),{"1","60"})
        self.assertEqual(json.loads(encode(r)),r)

    def test_boundary(self):
        with self.assertRaisesRegex(ValueError,"INVALID_CAPTURE_METADATA"):
            row(recv=MIN_RECEIVE_NS-1)

    def test_unknown_asset(self):
        self.assertIsNone(row(asset=9))

    def test_ignore_unrelated(self):
        self.assertIsNone(normalize('{"name":"profile","msg":{"private":"x"}}',
            ids=IDS,receive_ns=T,monotonic_ns=1,session="s",sequence=1))

    def test_duplicate(self):
        a=Annotator("s")
        first=a.add(row())
        second=a.add(row(2))
        self.assertFalse(first["quality"]["duplicate_in_cache"])
        self.assertTrue(second["quality"]["duplicate_in_cache"])
        self.assertEqual(second["quality"]["duplicate_of_sequence"],1)
        self.assertEqual(a.report()["counts"]["records"],2)

    def test_same_time_different_price(self):
        a=Annotator("s")
        a.add(row())
        q=a.add(row(2,price=1.25))["quality"]
        self.assertFalse(q["duplicate_in_cache"])
        self.assertTrue(q["same_as_highwater_timestamp"])

    def test_same_price_new_time(self):
        a=Annotator("s")
        a.add(row())
        self.assertFalse(a.add(row(2,at=T+1))["quality"]["duplicate_in_cache"])

    def test_out_of_order_highwater(self):
        a=Annotator("s")
        a.add(row(at=T+10))
        self.assertTrue(a.add(row(2,at=T+2))["quality"]["out_of_order"])
        self.assertTrue(a.add(row(3,at=T+5))["quality"]["out_of_order"])

    def test_asset_isolation(self):
        a=Annotator("s")
        a.add(row(at=T+10))
        self.assertFalse(a.add(row(2,asset=2))["quality"]["out_of_order"])

    def test_cache_eviction(self):
        a=Annotator("s",capacity=1)
        a.add(row())
        a.add(row(2,at=T+1))
        self.assertFalse(a.add(row(3))["quality"]["duplicate_in_cache"])
        self.assertEqual(a.report()["counts"]["cache_evictions"],2)

    def test_session(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SESSION"):
            Annotator("s").add(row(session="other"))

    def test_order(self):
        a=Annotator("s")
        a.add(row(mono=10))
        for r in (row(),row(2,mono=9)):
            with self.assertRaisesRegex(ValueError,"INVALID_RECEIVE_ORDER"):
                a.add(r)

    def test_hash(self):
        r=row()
        r["payload"]["value"]=9
        with self.assertRaisesRegex(ValueError,"EVENT_HASH_MISMATCH"):
            Annotator("s").add(r)

    def test_input_unchanged(self):
        r=row()
        prior=deepcopy(r)
        Annotator("s").add(r)
        self.assertEqual(r,prior)

    def test_timesync(self):
        r=normalize(json.dumps({"name":"timeSync","msg":T//10**6}),ids=IDS,
                    receive_ns=T,monotonic_ns=1,session="s",sequence=1)
        a=Annotator("s")
        self.assertEqual(a.add(r)["quality"]["timestamp_unit_candidate"],"ms")
        self.assertFalse(a.report()["authorizes_trades"])
        self.assertFalse(a.report()["authorizes_learning"])

if __name__=="__main__":
    unittest.main()
