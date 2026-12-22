"""Development-only capture pipeline. No orders, no automatic reconnect."""
import time
import json
from queue import Queue, Full, Empty
from threading import Thread, Lock, Event
from esquema_intravela_v2 import normalize
from almacenar_intravela_v2 import SegmentWriter,atomic_json
from pathlib import Path
from recopilar_velas_prospectivas import ACTIVOS
from telemetria_intravela_v2 import Timing
from monitor_intravela_v2 import Monitor
from recursos_disco_intravela_v2 import DiskBudget,DiskLimit,MIB,GIB

# Research-only conservative scheduling guard, not a network latency metric.
MAX_CAPTURE_PAUSE_NS=5_000_000_000
# Keep the original market-frame limit. Only a single larger catalog frame
# may be in flight, and only an explicitly recognized catalog is ignored.
MAX_MARKET_FRAME_UNITS=1024*1024
MAX_CATALOG_FRAME_UNITS=16*1024*1024
CATALOG_CHANNELS=frozenset(("initialization-data","api_option_init_all_result"))

def _unique_object(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:
            raise ValueError("DUPLICATE_JSON_KEY")
        obj[key]=value
    return obj

def _is_large_catalog(raw):
    message=json.loads(raw,object_pairs_hook=_unique_object)
    return (isinstance(message,dict)
            and isinstance(message.get("name"),str)
            and message["name"] in CATALOG_CHANNELS
            and isinstance(message.get("msg"),dict))

class CaptureContinuity:
    def __init__(self):
        self.previous=(time.monotonic_ns(),time.time_ns())
        self.phase="INITIALIZATION"
        self.previous_phase=self.phase
        self.checks=0
        self.max_monotonic_ns=0
        self.max_abs_wall_ns=0
        self.first_breach=None

    def report(self):
        return dict(limit_ns=MAX_CAPTURE_PAUSE_NS,checks=self.checks,
                    max_monotonic_ns=self.max_monotonic_ns,max_abs_wall_ns=self.max_abs_wall_ns,
                    first_breach=self.first_breach)

    def check(self):
        now=(time.monotonic_ns(),time.time_ns())
        mono,wall=(a-b for a,b in zip(now,self.previous))
        self.previous=now
        self.checks+=1
        self.max_monotonic_ns=max(self.max_monotonic_ns,mono)
        self.max_abs_wall_ns=max(self.max_abs_wall_ns,abs(wall))
        before=self.previous_phase
        self.previous_phase=self.phase
        if mono<0 or mono>MAX_CAPTURE_PAUSE_NS or abs(wall)>MAX_CAPTURE_PAUSE_NS:
            if self.first_breach is None:
                self.first_breach=dict(monotonic_delta_ns=mono,wall_delta_ns=wall,
                    monotonic_exceeded=mono<0 or mono>MAX_CAPTURE_PAUSE_NS,
                    wall_exceeded=abs(wall)>MAX_CAPTURE_PAUSE_NS,
                    previous_phase=before,current_phase=self.phase)
            raise RuntimeError("CAPTURE_PROCESS_GAP")

class Receiver:
    def __init__(self,writer,ids,capacity=4096):
        if type(capacity) is not int or capacity<1:
            raise ValueError("INVALID_QUEUE_CAPACITY")
        self.writer=writer
        self.ids=dict(ids)
        self.queue=Queue(capacity)
        self.lock=Lock()
        self.stop=Event()
        self.failed=Event()
        self.reason=None
        self.failure_frame=None
        self.large_frame_pending=False
        self.large_catalog_ignored=0
        self.sequence=0
        self.accepted=0
        self.ignored=0
        self.written=0
        self.highwater=0
        self.timing=Timing()
        self.thread=Thread(target=self._consume,daemon=True)
        self.thread.start()

    def _fail_locked(self,reason,frame=None):
        if self.reason is None:
            self.reason=reason
            self.failure_frame=frame
        self.failed.set()

    def fail(self,reason,frame=None):
        with self.lock:
            self._fail_locked(reason,frame)

    def offer(self,raw):
        # Only enqueue immutable payloads. No disk IO in callback.
        with self.lock:
            if self.stop.is_set() or self.failed.is_set():
                return
            self.sequence+=1
            if not isinstance(raw,(str,bytes)):
                self._fail_locked("INVALID_FRAME_TYPE",{"type":type(raw).__name__})
                return
            length=len(raw)
            frame={"type":type(raw).__name__,"length_units":length}
            large=length>MAX_MARKET_FRAME_UNITS
            if length>MAX_CATALOG_FRAME_UNITS:
                self._fail_locked("OVERSIZE_FRAME_LIMIT",frame)
                return
            if large and self.large_frame_pending:
                self._fail_locked("OVERSIZE_FRAME_BACKLOG",frame)
                return
            item=(raw,time.time_ns(),time.monotonic_ns(),self.sequence,time.perf_counter_ns())
            try:
                self.queue.put_nowait(item)
            except Full:
                self._fail_locked("QUEUE_FULL",frame)
                return
            if large:
                self.large_frame_pending=True
            self.accepted+=1
            self.highwater=max(self.highwater,self.queue.qsize())

    def _consume(self):
        try:
            while not self.stop.is_set() or not self.queue.empty():
                try:
                    raw,recv,mono,seq,received_perf=self.queue.get(timeout=.05)
                except Empty:
                    continue
                begin=time.perf_counter_ns()
                dequeued=time.monotonic_ns()
                self.timing.observe("queue_wait",mono,dequeued,seq)
                if len(raw)>MAX_MARKET_FRAME_UNITS:
                    frame={"type":type(raw).__name__,"length_units":len(raw)}
                    try:
                        is_catalog=_is_large_catalog(raw)
                    except (ValueError,TypeError,RecursionError):
                        self.fail("OVERSIZE_FRAME_MALFORMED",frame)
                        return
                    if not is_catalog:
                        self.fail("OVERSIZE_FRAME_NOT_CATALOG",frame)
                        return
                    # No catalog payload is saved. Accounting remains exact.
                    self.timing.observe("normalize",begin,time.perf_counter_ns(),seq)
                    with self.lock:
                        self.ignored+=1
                        self.large_catalog_ignored+=1
                        self.large_frame_pending=False
                    continue
                row=normalize(raw,ids=self.ids,receive_ns=recv,monotonic_ns=mono,
                              session=self.writer.session,sequence=seq)
                normalized_perf=time.perf_counter_ns()
                self.timing.observe("normalize",begin,normalized_perf,seq)
                if row is None:
                    self.ignored+=1
                else:
                    row["processing_perf"]=dict(received_ns=received_perf,dequeued_ns=begin,normalized_ns=normalized_perf)
                    row["processing"]=dict(dequeued_ns=dequeued,normalized_ns=time.monotonic_ns())
                    begin=time.perf_counter_ns()
                    self.writer.append(row)
                    self.timing.observe("writer_append",begin,time.perf_counter_ns(),seq)
                    self.written+=1
        except DiskLimit as exc:
            self.fail(str(exc))
        except BaseException as exc:
            self.fail("CONSUMER_"+type(exc).__name__)

    def finish(self,*,complete=False,timeout=30):
        with self.lock:
            self.stop.set()
        self.thread.join(timeout)
        if self.thread.is_alive():
            self.fail("DRAIN_TIMEOUT")
            # Never seal while worker may still be writing.
            raise RuntimeError("DRAIN_TIMEOUT")
        if self.accepted!=self.ignored+self.written:
            self.fail("QUEUE_ACCOUNTING_MISMATCH")
        begin=time.perf_counter_ns()
        manifest=self.writer.finish(complete=complete and not self.failed.is_set())
        self.timing.observe("writer_finish",begin,time.perf_counter_ns())
        return dict(manifest=manifest,reason=self.reason,accepted=self.accepted,
                    ignored=self.ignored,written=self.written,highwater=self.highwater,
                    timing=self.timing.report(),large_catalog_ignored=self.large_catalog_ignored,
                    failure_frame=self.failure_frame,
                    authorizes_trades=False,authorizes_learning=False)

def validate_duration(seconds, *, extended=False, deep_context=False, compression_level=None, disk_budget=None):
    if type(deep_context) is not bool or (deep_context and extended is not True):
        raise ValueError("DEEP_CONTEXT_REQUIRES_EXTENDED")
    limit=14400 if deep_context else (3600 if extended else 900)
    minimum=3601 if deep_context else 10
    if type(extended) is not bool or type(seconds) is not int or not minimum<=seconds<=limit:
        raise ValueError("INVALID_DURATION")
    if extended and (type(compression_level) is not int or not 1<=compression_level<=9 or not isinstance(disk_budget,DiskBudget)):
        raise ValueError("EXTENDED_REQUIRES_COMPRESSION_AND_DISK_BUDGET")
    if deep_context and (disk_budget.min_free<2*GIB or not 128*MIB<=disk_budget.max_session<=512*MIB):
        raise ValueError("INVALID_DEEP_CONTEXT_DISK_LIMITS")


def capture(iq,root,session,seconds,*,capacity=4096,compression_level=None,disk_budget=None,extended=False,deep_context=False):
    validate_duration(seconds,extended=extended,deep_context=deep_context,compression_level=compression_level,disk_budget=disk_budget)
    if iq.get_balance_mode()!="PRACTICE":
        raise RuntimeError("PRACTICE_CAPTURE_REQUIRED")
    codes=iq.get_all_ACTIVES_OPCODE()
    if any(a not in codes for a in ACTIVOS):
        raise RuntimeError("MISSING_ASSET_OPCODE")
    ids={str(codes[a]):a for a in ACTIVOS}
    if len(ids)!=len(ACTIVOS):
        raise RuntimeError("DUPLICATE_OPCODE")
    api=iq.api
    client=api.websocket_client
    ws=client.wss
    original=ws.on_message
    handler=client.on_message
    continuity=CaptureContinuity()
    def check():
        continuity.check()
        if iq.get_balance_mode()!="PRACTICE":
            raise RuntimeError("PRACTICE_MODE_LOST")
        if iq.api is not api or api.websocket_client is not client or client.wss is not ws:
            raise RuntimeError("SESSION_LOST_IDENTITY")
        if not iq.check_connect():
            raise RuntimeError("SESSION_LOST")
    check()
    if type(capacity) is not int or capacity<1:
        raise ValueError("INVALID_QUEUE_CAPACITY")
    receiver=Receiver(SegmentWriter(root,session,compression_level=compression_level,
                                    disk_budget=disk_budget),ids,capacity)
    def observe(*args):
        raw=args[-1]
        start=time.perf_counter_ns()
        receiver.timing.entry(start)
        receiver.offer(raw)
        queued=time.perf_counter_ns()
        receiver.timing.observe("enqueue",start,queued)
        try:
            return handler(raw)
        except BaseException:
            receiver.fail("HANDLER_FAILURE")
            raise
        finally:
            receiver.timing.observe("original_handler",queued,time.perf_counter_ns())
    monitor=Monitor(receiver.timing)
    complete=False
    subscribed=[]
    activity=None
    report=None
    try:
        monitor.start()
        ws.on_message=observe
        for asset in ACTIVOS:
            continuity.phase="SUBSCRIPTION"
            check()
            if receiver.failed.is_set():
                raise RuntimeError("CAPTURE_FAILED:"+str(receiver.reason))
            for size in iq.size:
                api.real_time_candles_maxdict_table[asset][size]=2
            api.subscribe_all_size(codes[asset])
            subscribed.append(codes[asset])
        started=time.monotonic()
        deadline=started+seconds
        next_progress=started+60
        if deep_context:
            print(f"CAPTURE_PROGRESS elapsed=0s total={seconds}s remaining={seconds}s "
                  f"written={receiver.written} (solo datos; no ordenes)",flush=True)
        while True:
            now=time.monotonic()
            if now>=deadline:
                break
            begin=time.perf_counter_ns()
            continuity.phase="CAPTURE_LOOP"
            check()
            receiver.timing.observe("session_check",begin,time.perf_counter_ns())
            if receiver.failed.is_set():
                raise RuntimeError("CAPTURE_FAILED:"+str(receiver.reason))
            if deep_context and now>=next_progress:
                elapsed=int(now-started)
                print(f"CAPTURE_PROGRESS elapsed={elapsed}s total={seconds}s "
                      f"remaining={seconds-elapsed}s written={receiver.written}",flush=True)
                next_progress=now+60
            time.sleep(.25)
        continuity.phase="DEADLINE"
        check()
        complete=True
    except BaseException as exc:
        reason=str(exc) if type(exc) is RuntimeError and str(exc) in ("SESSION_LOST","SESSION_LOST_IDENTITY","PRACTICE_MODE_LOST","CAPTURE_PROCESS_GAP") else "CAPTURE_"+type(exc).__name__
        receiver.fail(reason)
        raise
    finally:
        ws.on_message=original
        try:
            if complete:
                try:
                    for code in subscribed:
                        continuity.phase="UNSUBSCRIPTION"
                        check()
                        api.unsubscribe_all_size(code)
                    check()
                except Exception as exc:
                    receiver.fail("CAPTURE_PROCESS_GAP" if str(exc)=="CAPTURE_PROCESS_GAP" else "UNSUBSCRIBE_FAILED")
            try:
                activity=monitor.finish()
            finally:
                try:
                    continuity.phase="FINALIZATION"
                    continuity.check()
                except RuntimeError as exc:
                    receiver.fail(str(exc))
                report=receiver.finish(complete=complete)
        finally:
            if not complete or report is None or report["manifest"]["capture_state"]!="COMPLETE":
                diagnostic=dict(status="CAPTURE_INTERRUPTED",session=session,
                                reason=receiver.reason or "FINALIZATION_FAILED",
                                accepted=receiver.accepted,ignored=receiver.ignored,
                                written=receiver.written,highwater=receiver.highwater,
                                consumer_alive=receiver.thread.is_alive(),
                                timing=receiver.timing.report(),activity=activity,continuity=continuity.report(),
                                authorizes_trades=False,authorizes_learning=False,
                                evaluation_sealed=True)
                atomic_json(Path(root)/(session+"_failure.json"),diagnostic)
    report["activity"]=activity
    if report["manifest"]["capture_state"]!="COMPLETE":
        raise RuntimeError("INCOMPLETE_CAPTURE:"+str(report["reason"]))
    return report
