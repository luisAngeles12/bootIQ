import json
import unittest
from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import patch
import diagnosticar_intravela_practice as m


class FakeIQ:
    def __init__(self):
        self.mode="PRACTICE"
        self.connected=True
        self.codes={a:i+1 for i,a in enumerate(m.ACTIVOS)}
        self.size=list(m.SIZES)
        self.calls=[]
        self.received=[]
        self.ws=SimpleNamespace(on_message=self.received.append)
        self.api=SimpleNamespace(websocket_client=SimpleNamespace(wss=self.ws,on_message=self.received.append),
            real_time_candles_maxdict_table=defaultdict(dict),
            subscribe_all_size=self.all_size,subscribe=self.subscribe)

    def get_balance_mode(self):
        return self.mode

    def check_connect(self):
        return self.connected

    def get_all_ACTIVES_OPCODE(self):
        return self.codes

    def all_size(self,code):
        self.calls.append(("all",code))
        self.ws.on_message(json.dumps({"name":"candles-generated","msg":{
            "active_id":code,"at":123,"ask":1.2,"bid":1.1,"value":1.15,
            "candles":{"60":{},"5":{}}}}))

    def subscribe(self,code,size):
        self.calls.append(("one",code,size))

    def subscribe_commission_changed(self,kind):
        self.calls.append(("commission",kind))


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.p=m.Probe({"1":"A","2":"B"})

    def emit(self,name,data):
        self.p.observe(json.dumps(dict(name=name,msg=data)))

    def test_candle_fields(self):
        self.emit("candles-generated",dict(active_id=1,at=123,ask=2,bid=1,
                                         candles={"5":{},"60":{}}))
        g=self.p.report()["groups"]["A"]["candles-generated"]
        self.assertEqual(g["sizes"],{"5":1,"60":1})
        self.assertEqual(g["fields"]["bid"],1)
        self.assertEqual(g["at_types"],{"int":1})

    def test_single_size(self):
        self.emit("candle-generated",dict(active_id=1,size=15,close=2))
        self.assertEqual(self.p.report()["groups"]["A"]["candle-generated"]["sizes"],{"15":1})

    def test_repeated(self):
        for v in (1,1,2,1):
            self.emit("candle-generated",dict(active_id=1,size=1,close=v))
        self.assertEqual(self.p.report()["groups"]["A"]["candle-generated"]["repeated"],1)

    def test_commission_filter(self):
        for kind in ("digital-option","turbo-option"):
            self.emit("commission-changed",dict(active_id=1,instrument_type=kind,commission={"value":17}))
        self.assertEqual(self.p.report()["groups"]["A"]["commission-changed"]["count"],1)

    def test_timesync(self):
        for v in (123,"123",True):
            self.emit("timeSync",v)
        self.assertEqual(self.p.report()["counts"],{"timeSync":3,"timeSync_numeric":1})

    def test_invalid(self):
        for raw in ("bad","[]",'{"name":"candle-generated","msg":null}'):
            self.p.observe(raw)
        self.assertEqual(self.p.report()["invalid"],3)

    def test_unknown_and_unrelated(self):
        self.emit("candle-generated",dict(active_id=9,size=60))
        self.emit("profile",{"secret":"not retained"})
        self.assertEqual(self.p.report()["groups"],{"A":{},"B":{}})
        self.assertNotIn("profile",self.p.report()["counts"])

    def test_snapshot(self):
        self.emit("candle-generated",dict(active_id=1,size=60))
        a=self.p.report()
        self.emit("candle-generated",dict(active_id=1,size=60))
        self.assertEqual(a["groups"]["A"]["candle-generated"]["sizes"],{"60":1})
        json.dumps(a,allow_nan=False)

    def test_success(self):
        iq=FakeIQ()
        original=iq.ws.on_message
        with patch.object(m.time,"monotonic",side_effect=[0,0,11,11]):
            r=m.run(iq,10)
        self.assertIs(iq.ws.on_message,original)
        self.assertEqual(len(iq.received),5)
        self.assertEqual(len(iq.calls),26)
        self.assertEqual(iq.calls[-1],("commission","turbo-option"))
        self.assertEqual(r["counts"]["candles-generated"],5)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])

    def test_legacy_dispatcher_not_reentered(self):
        iq=FakeIQ()
        def dispatcher(*args):
            raise AssertionError("legacy dispatcher must not be invoked")
        iq.ws.on_message=dispatcher
        original=iq.ws.on_message
        with patch.object(m.time,"monotonic",side_effect=[0,0,11,11]):
            r=m.run(iq,10)
        self.assertIs(iq.ws.on_message,original)
        self.assertEqual(len(iq.received),5)
        self.assertEqual(r["counts"]["candles-generated"],5)

    def test_dispatch_with_socket_argument(self):
        iq=FakeIQ()
        def send(code):
            iq.ws.on_message(iq.ws,json.dumps({"name":"timeSync","msg":123}))
        iq.api.subscribe_all_size=send
        with patch.object(m.time,"monotonic",side_effect=[0,0,11,11]):
            r=m.run(iq,10)
        self.assertEqual(r["counts"]["timeSync"],5)
        self.assertEqual(len(iq.received),5)

    def test_real_blocked(self):
        iq=FakeIQ()
        iq.mode="REAL"
        with self.assertRaisesRegex(RuntimeError,"PRACTICE_PROBE_REQUIRED"):
            m.run(iq,10)
        self.assertEqual(iq.calls,[])

    def test_invalid_duration(self):
        iq=FakeIQ()
        for n in (9,121):
            with self.assertRaisesRegex(RuntimeError,"PRACTICE_PROBE_REQUIRED"):
                m.run(iq,n)
        self.assertEqual(iq.calls,[])

    def test_missing_opcode(self):
        iq=FakeIQ()
        iq.codes.pop(m.ACTIVOS[0])
        with self.assertRaisesRegex(RuntimeError,"MISSING_ASSET_OPCODE"):
            m.run(iq,10)

    def test_duplicate_opcode(self):
        iq=FakeIQ()
        iq.codes[m.ACTIVOS[1]]=iq.codes[m.ACTIVOS[0]]
        with self.assertRaisesRegex(RuntimeError,"DUPLICATE_OPCODE"):
            m.run(iq,10)

    def test_disconnect(self):
        iq=FakeIQ()
        original=iq.ws.on_message
        def lost(code):
            iq.connected=False
        iq.api.subscribe_all_size=lost
        with self.assertRaisesRegex(RuntimeError,"SESSION_LOST"):
            m.run(iq,10)
        self.assertIs(iq.ws.on_message,original)
        self.assertEqual(iq.calls,[])

    def test_mode_change(self):
        iq=FakeIQ()
        original=iq.ws.on_message
        def changed(code):
            iq.mode="REAL"
        iq.api.subscribe_all_size=changed
        with self.assertRaisesRegex(RuntimeError,"SESSION_LOST"):
            m.run(iq,10)
        self.assertIs(iq.ws.on_message,original)

    def test_socket_change(self):
        iq=FakeIQ()
        original=iq.ws.on_message
        def changed(code):
            iq.api.websocket_client.wss=object()
        iq.api.subscribe_all_size=changed
        with self.assertRaisesRegex(RuntimeError,"SESSION_LOST"):
            m.run(iq,10)
        self.assertIs(iq.ws.on_message,original)

    def test_subscription_error(self):
        iq=FakeIQ()
        original=iq.ws.on_message
        def failure(code):
            raise OSError("network")
        iq.api.subscribe_all_size=failure
        with self.assertRaises(OSError):
            m.run(iq,10)
        self.assertIs(iq.ws.on_message,original)


if __name__=="__main__":
    unittest.main()
