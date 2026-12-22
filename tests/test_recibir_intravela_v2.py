import json
import tempfile
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from collections import defaultdict
from unittest.mock import patch

from almacenar_intravela_v2 import SegmentWriter, verify
from recibir_intravela_v2 import Receiver, capture, ACTIVOS, CaptureContinuity, validate_duration, MAX_MARKET_FRAME_UNITS, MAX_CATALOG_FRAME_UNITS
from recursos_disco_intravela_v2 import DiskBudget,MIB,GIB

T=1796800000000000000
RAW=json.dumps({"name":"timeSync","msg":T//10**6})

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def receiver(self,capacity=4096):
        w=SegmentWriter(self.root,"s")
        r=Receiver(w,{},capacity)
        self.addCleanup(lambda: r.finish() if not w.closed else None)
        return r

    def test_drain_and_verify(self):
        r=self.receiver()
        with patch("recibir_intravela_v2.time.time_ns",return_value=T):
            for _ in range(10):
                r.offer(RAW)
            r.offer('{"name":"profile","msg":{"private":"discard"}}')
        report=r.finish(complete=True)
        self.assertEqual((report["accepted"],report["ignored"],report["written"]),(11,1,10))
        self.assertEqual(verify(r.writer.path)["records"],10)

    def test_explicit_failure(self):
        r=self.receiver()
        with patch("recibir_intravela_v2.time.time_ns",return_value=T):
            r.offer(RAW)
        r.fail("SESSION_LOST")
        report=r.finish(complete=True)
        self.assertEqual(report["reason"],"SESSION_LOST")
        self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")
        with self.assertRaises(ValueError):
            verify(r.writer.path)

    def test_overflow(self):
        r=self.receiver(1)
        entered=Event()
        release=Event()
        original=r.writer.append
        def slow(row):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("TEST_TIMEOUT")
            original(row)
        try:
            with patch.object(r.writer,"append",side_effect=slow), patch("recibir_intravela_v2.time.time_ns",return_value=T):
                r.offer(RAW)
                self.assertTrue(entered.wait(5))
                r.offer(RAW)
                r.offer(RAW)
                release.set()
                report=r.finish(complete=True)
        finally:
            release.set()
        self.assertEqual(report["reason"],"QUEUE_FULL")
        self.assertEqual(report["accepted"],2)
        self.assertEqual(report["written"],2)
        self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")

    def test_malformed(self):
        r=self.receiver()
        with patch("recibir_intravela_v2.time.time_ns",return_value=T):
            r.offer("not json")
        report=r.finish(complete=True)
        self.assertTrue(report["reason"].startswith("CONSUMER_"))
        self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")

    def test_oversize(self):
        r=self.receiver()
        r.offer("x"*(1024*1024+1))
        report=r.finish(complete=True)
        self.assertEqual(report["reason"],"OVERSIZE_FRAME_MALFORMED")
        self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")
        self.assertEqual(report["failure_frame"]["length_units"],MAX_MARKET_FRAME_UNITS+1)

    def test_large_catalog_ignored_market_kept(self):
        for name in ("initialization-data","api_option_init_all_result"):
            with self.subTest(name=name):
                w=SegmentWriter(self.root,name)
                r=Receiver(w,{})
                raw=json.dumps({"name":name,"msg":{"catalog":"x"*MAX_MARKET_FRAME_UNITS}})
                with patch("recibir_intravela_v2.time.time_ns",return_value=T):
                    r.offer(raw)
                    r.offer(RAW)
                report=r.finish(complete=True)
                self.assertEqual((report["accepted"],report["ignored"],report["written"]),(2,1,1))
                self.assertEqual(report["large_catalog_ignored"],1)
                self.assertEqual(verify(w.path)["records"],1)
                self.assertFalse(r.large_frame_pending)

    def test_large_market_and_unknown_fail_closed(self):
        for name in ("candles-generated","timeSync","unknown-channel"):
            with self.subTest(name=name):
                w=SegmentWriter(self.root,name)
                r=Receiver(w,{})
                r.offer(json.dumps({"name":name,"msg":{"data":"x"*MAX_MARKET_FRAME_UNITS}}))
                report=r.finish(complete=True)
                self.assertEqual(report["reason"],"OVERSIZE_FRAME_NOT_CATALOG")
                self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")
                self.assertEqual(report["written"],0)

    def test_large_ambiguous_json_rejected(self):
        r=self.receiver()
        r.offer('{"name":"initialization-data","name":"candles-generated","msg":{"data":"'
                +"x"*MAX_MARKET_FRAME_UNITS+'"}}')
        report=r.finish(complete=True)
        self.assertEqual(report["reason"],"OVERSIZE_FRAME_MALFORMED")
        self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")

    def test_invalid_type_and_hard_limit(self):
        for session,raw,reason in (
                ("type",None,"INVALID_FRAME_TYPE"),
                ("limit",b"x"*(MAX_CATALOG_FRAME_UNITS+1),"OVERSIZE_FRAME_LIMIT")):
            r=Receiver(SegmentWriter(self.root,session),{})
            r.offer(raw)
            report=r.finish(complete=True)
            self.assertEqual(report["reason"],reason)
            self.assertEqual(report["accepted"],0)
            self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")

    def test_only_one_large_frame_pending(self):
        r=self.receiver()
        entered=Event()
        release=Event()
        raw=json.dumps({"name":"initialization-data","msg":{"data":"x"*MAX_MARKET_FRAME_UNITS}})
        def wait_catalog(_):
            entered.set()
            self.assertTrue(release.wait(5))
            return True
        try:
            with patch("recibir_intravela_v2._is_large_catalog",side_effect=wait_catalog):
                r.offer(raw)
                self.assertTrue(entered.wait(5))
                r.offer(raw)
                release.set()
                report=r.finish(complete=True)
        finally:
            release.set()
        self.assertEqual(report["reason"],"OVERSIZE_FRAME_BACKLOG")
        self.assertEqual(report["accepted"],1)
        self.assertEqual(report["ignored"],1)
        self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")

    def test_empty_capture(self):
        r=self.receiver()
        self.assertEqual(r.finish(complete=True)["manifest"]["capture_state"],"INCOMPLETE")

    def test_writer_failure(self):
        r=self.receiver()
        with patch.object(r.writer,"append",side_effect=OSError("disk")), patch("recibir_intravela_v2.time.time_ns",return_value=T):
            r.offer(RAW)
            report=r.finish(complete=True)
        self.assertEqual(report["reason"],"CONSUMER_OSError")
        self.assertEqual(report["manifest"]["capture_state"],"INCOMPLETE")

    def fake(self):
        received=[]
        ws=SimpleNamespace(on_message=lambda *args: None)
        client=SimpleNamespace(wss=ws,on_message=received.append)
        codes={a:i+1 for i,a in enumerate(ACTIVOS)}
        def subscribe(code):
            ws.on_message(ws,RAW)
        api=SimpleNamespace(websocket_client=client,
            real_time_candles_maxdict_table=defaultdict(dict),subscribe_all_size=subscribe,
            unsubscribe_all_size=lambda code: None)
        iq=SimpleNamespace(api=api,size=[1,60],get_balance_mode=lambda:"PRACTICE",
            get_all_ACTIVES_OPCODE=lambda:codes,check_connect=lambda:True)
        return iq,ws,received

    def test_capture(self):
        iq,ws,received=self.fake()
        original=ws.on_message
        cancelled=[]
        def unsubscribe(code):
            self.assertIs(ws.on_message,original)
            cancelled.append(code)
        iq.api.unsubscribe_all_size=unsubscribe
        with patch("recibir_intravela_v2.time.time_ns",return_value=T), patch("recibir_intravela_v2.time.monotonic",side_effect=[0,11]):
            r=capture(iq,self.root,"s",10)
        self.assertIs(ws.on_message,original)
        self.assertEqual(len(received),5)
        self.assertEqual(r["written"],5)
        self.assertEqual(cancelled,list(iq.get_all_ACTIVES_OPCODE().values()))
        self.assertEqual(verify(self.root/"s")["records"],5)

    def test_capture_late_large_catalog_before_market(self):
        iq,ws,received=self.fake()
        original_subscribe=iq.api.subscribe_all_size
        large=json.dumps({"name":"initialization-data","msg":{"catalog":"x"*MAX_MARKET_FRAME_UNITS}})
        first=[True]
        def subscribe(code):
            if first[0]:
                first[0]=False
                ws.on_message(ws,large)
            original_subscribe(code)
        iq.api.subscribe_all_size=subscribe
        with patch("recibir_intravela_v2.time.time_ns",return_value=T), patch("recibir_intravela_v2.time.monotonic",side_effect=[0,11]):
            r=capture(iq,self.root,"s",10)
        self.assertEqual(received[0],large)
        self.assertEqual(r["large_catalog_ignored"],1)
        self.assertEqual(r["written"],5)
        self.assertEqual(verify(self.root/"s")["records"],5)

    def test_deep_context_duration_and_disk_guards(self):
        budget=DiskBudget()
        for seconds,opts in (
            (901,{}), (3601,{"extended":True}),
            (14400,{"deep_context":True}),
            (3600,{"extended":True,"deep_context":True}),
            (14401,{"extended":True,"deep_context":True}),
            (14400,{"extended":True,"deep_context":1}),
        ):
            with self.subTest(seconds=seconds,opts=opts), self.assertRaises(ValueError):
                validate_duration(seconds,compression_level=6,disk_budget=budget,**opts)
        for seconds in (3601,14400):
            validate_duration(seconds,extended=True,deep_context=True,
                              compression_level=6,disk_budget=budget)
        for invalid in (None,DiskBudget(min_free=GIB),DiskBudget(max_session=513*MIB)):
            with self.assertRaises(ValueError):
                validate_duration(14400,extended=True,deep_context=True,
                                  compression_level=6,disk_budget=invalid)
        with self.assertRaises(ValueError):
            validate_duration(14400,extended=True,deep_context=True,disk_budget=budget)

    def test_deep_context_capture_simulated_deadline(self):
        iq,ws,_=self.fake()
        original=ws.on_message
        budget=DiskBudget(usage=lambda _:SimpleNamespace(free=10*GIB))
        with patch("recibir_intravela_v2.time.time_ns",return_value=T), patch("recibir_intravela_v2.time.monotonic",side_effect=[0,14401]):
            r=capture(iq,self.root,"s",14400,extended=True,deep_context=True,
                      compression_level=6,disk_budget=budget)
        self.assertIs(ws.on_message,original)
        manifest=verify(self.root/"s")
        self.assertEqual(manifest["records"],5)
        self.assertEqual(manifest["annotation"]["capacity"],100000)
        self.assertFalse(manifest["authorizes_trades"])
        self.assertFalse(manifest["authorizes_learning"])
        self.assertTrue(manifest["evaluation_sealed"])

    def test_deep_context_progress_flushes_without_changing_deadline(self):
        iq,_,_=self.fake()
        budget=DiskBudget(usage=lambda _:SimpleNamespace(free=10*GIB))
        with patch("recibir_intravela_v2.time.time_ns",return_value=T), patch("recibir_intravela_v2.time.monotonic",side_effect=[0,1,61,62,121,14401]), patch("recibir_intravela_v2.time.sleep"), patch("builtins.print") as output:
            r=capture(iq,self.root,"s",14400,extended=True,deep_context=True,
                      compression_level=6,disk_budget=budget)
        messages=[call.args[0] for call in output.call_args_list]
        self.assertEqual(len(messages),3)
        for elapsed,remaining,message in ((0,14400,messages[0]),(61,14339,messages[1]),(121,14279,messages[2])):
            self.assertIn(f"elapsed={elapsed}s",message)
            self.assertIn(f"remaining={remaining}s",message)
        self.assertTrue(all(call.kwargs["flush"] for call in output.call_args_list))
        self.assertEqual(r["manifest"]["capture_state"],"COMPLETE")

    def test_unsubscribe_failure_rejects_capture(self):
        iq,ws,_=self.fake()
        original=ws.on_message
        def fail(code):
            raise TimeoutError("unsubscribe")
        iq.api.unsubscribe_all_size=fail
        with patch("recibir_intravela_v2.time.time_ns",return_value=T), patch("recibir_intravela_v2.time.monotonic",side_effect=[0,11]):
            with self.assertRaisesRegex(RuntimeError,"INCOMPLETE_CAPTURE:UNSUBSCRIBE_FAILED"):
                capture(iq,self.root,"s",10)
        self.assertIs(ws.on_message,original)
        with self.assertRaises(ValueError):
            verify(self.root/"s")

    def test_real_blocked(self):
        iq,ws,_=self.fake()
        iq.get_balance_mode=lambda:"REAL"
        with self.assertRaisesRegex(RuntimeError,"PRACTICE_CAPTURE_REQUIRED"):
            capture(iq,self.root,"s",10)
        self.assertFalse((self.root/"s").exists())

    def test_disconnect(self):
        iq,ws,_=self.fake()
        original=ws.on_message
        def lost(code):
            iq.check_connect=lambda:False
        iq.api.subscribe_all_size=lost
        with self.assertRaisesRegex(RuntimeError,"SESSION_LOST"):
            capture(iq,self.root,"s",10)
        self.assertIs(ws.on_message,original)
        with self.assertRaises(ValueError):
            verify(self.root/"s")

    def test_socket_replaced(self):
        iq,ws,_=self.fake()
        def changed(code):
            iq.api.websocket_client.wss=object()
        iq.api.subscribe_all_size=changed
        with self.assertRaisesRegex(RuntimeError,"SESSION_LOST"):
            capture(iq,self.root,"s",10)

    def test_process_gap_at_deadline_rejects_capture(self):
        iq,ws,_=self.fake()
        original=ws.on_message
        with patch("recibir_intravela_v2.time.monotonic",side_effect=[0,3601]), patch.object(CaptureContinuity,"check",autospec=True,side_effect=[None]*6+[RuntimeError("CAPTURE_PROCESS_GAP"),None]):
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_PROCESS_GAP"):
                capture(iq,self.root,"s",10)
        self.assertIs(ws.on_message,original)
        failure=json.loads((self.root/"s_failure.json").read_text())
        self.assertEqual(failure["reason"],"CAPTURE_PROCESS_GAP")
        self.assertFalse(failure["authorizes_trades"])
        with self.assertRaises(ValueError):
            verify(self.root/"s")

    def test_continuity_monotonic_gap(self):
        with patch("recibir_intravela_v2.time.monotonic_ns",side_effect=[0,10_000_000_000]), patch("recibir_intravela_v2.time.time_ns",return_value=T):
            guard=CaptureContinuity()
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_PROCESS_GAP"):
                guard.check()

    def test_continuity_wall_gap_when_monotonic_stops(self):
        with patch("recibir_intravela_v2.time.monotonic_ns",side_effect=[0,250_000_000]), patch("recibir_intravela_v2.time.time_ns",side_effect=[T,T+10_000_000_000]):
            guard=CaptureContinuity()
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_PROCESS_GAP"):
                guard.check()

    def test_gap_retains_first_breach_and_original_threshold(self):
        with patch("recibir_intravela_v2.time.monotonic_ns",side_effect=[0,6_000_000_000,6_250_000_000]), patch("recibir_intravela_v2.time.time_ns",side_effect=[T,T+6_100_000_000,T+6_350_000_000]):
            guard=CaptureContinuity();guard.phase="CAPTURE_LOOP"
            with self.assertRaisesRegex(RuntimeError,"CAPTURE_PROCESS_GAP"):guard.check()
            guard.phase="FINALIZATION";guard.check()
            r=guard.report()
            self.assertEqual(r["limit_ns"],5_000_000_000)
            self.assertEqual(r["first_breach"]["monotonic_delta_ns"],6_000_000_000)
            self.assertEqual(r["first_breach"]["current_phase"],"CAPTURE_LOOP")
            self.assertTrue(r["first_breach"]["wall_exceeded"])
    def test_continuity_normal(self):
        with patch("recibir_intravela_v2.time.monotonic_ns",side_effect=[0,250_000_000]), patch("recibir_intravela_v2.time.time_ns",side_effect=[T,T+250_000_000]):
            CaptureContinuity().check()

if __name__=="__main__":
    unittest.main()
