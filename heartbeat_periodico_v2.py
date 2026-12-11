"""Periodic informational telemetry; never grants capture or recovery authority."""
import math
from threading import Event, Lock, Thread

class PeriodicHeartbeat:
    def __init__(self, heartbeat, *, interval=10.0):
        if isinstance(interval,bool) or not isinstance(interval,(int,float)) or not math.isfinite(interval) or interval<=0:
            raise ValueError("INVALID_HEARTBEAT_INTERVAL")
        self.heartbeat=heartbeat
        self.interval=interval
        self._lock=Lock()
        self._stop=Event()
        self._thread=None
        self._phase=None
        self._index=None
        self._error=None
        self._closed=False

    def _check_locked(self):
        if self._error is not None:
            raise RuntimeError("HEARTBEAT_WORKER_FAILED") from self._error
        if self._closed:
            raise RuntimeError("HEARTBEAT_WORKER_CLOSED")

    def check(self):
        with self._lock:
            self._check_locked()

    def start(self,phase="WAITING",*,index=None):
        with self._lock:
            self._check_locked()
            if self._thread is not None:
                raise RuntimeError("HEARTBEAT_ALREADY_STARTED")
            if phase in ("STOPPED","FINISHED"):
                raise ValueError("TERMINAL_PHASE_REQUIRES_CLOSE")
            self.heartbeat.pulse(phase,index=index)
            self._phase,self._index=phase,index
            self._thread=Thread(target=self._run,name="bootiq-heartbeat",daemon=True)
            self._thread.start()

    def _run(self):
        while not self._stop.wait(self.interval):
            with self._lock:
                if self._stop.is_set():
                    return
                try:
                    self.heartbeat.pulse(self._phase,index=self._index)
                except Exception as exc:
                    self._error=exc
                    self._stop.set()
                    return

    def phase(self,phase,*,index=None):
        with self._lock:
            self._check_locked()
            if self._thread is None:
                raise RuntimeError("HEARTBEAT_NOT_STARTED")
            if phase in ("STOPPED","FINISHED"):
                raise ValueError("TERMINAL_PHASE_REQUIRES_CLOSE")
            self.heartbeat.pulse(phase,index=index)
            self._phase,self._index=phase,index

    def close(self,phase="STOPPED",*,timeout=5.0):
        if phase not in ("STOPPED","FINISHED"):
            raise ValueError("INVALID_TERMINAL_PHASE")
        if isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not math.isfinite(timeout) or timeout<=0:
            raise ValueError("INVALID_JOIN_TIMEOUT")
        self._stop.set()
        thread=self._thread
        if thread is None:
            raise RuntimeError("HEARTBEAT_NOT_STARTED")
        thread.join(timeout)
        if thread.is_alive():
            raise RuntimeError("HEARTBEAT_JOIN_TIMEOUT")
        with self._lock:
            self._check_locked()
            self._closed=True
            return self.heartbeat.pulse(phase,index=self._index)
