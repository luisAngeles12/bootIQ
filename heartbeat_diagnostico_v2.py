"""Informational heartbeat for passive diagnostics. No liveness or recovery authority."""
import os
import time
import uuid
from pathlib import Path
from threading import Lock
from almacenar_intravela_v2 import atomic_json

class Heartbeat:
    PHASES = frozenset(("WAITING","ADMISSION","CAPTURE","VERIFYING","FINAL_AUDIT","STOPPED","FINISHED"))

    def __init__(self,path,*,clock=time.time_ns,monotonic=time.monotonic_ns):
        self.path=Path(path)
        self.clock=clock
        self.monotonic=monotonic
        self.run_id=uuid.uuid4().hex
        self.pid=os.getpid()
        self.sequence=0
        self.last_monotonic=None
        self.closed=False
        self.lock=Lock()
        if self.path.exists() or self.path.is_symlink():
            raise ValueError("NEW_HEARTBEAT_REQUIRED")

    def pulse(self,phase,*,index=None):
        with self.lock:
            if self.closed:
                raise RuntimeError("HEARTBEAT_CLOSED")
            if phase not in self.PHASES:
                raise ValueError("INVALID_HEARTBEAT_PHASE")
            if index is not None and (type(index) is not int or index<0):
                raise ValueError("INVALID_HEARTBEAT_INDEX")
            wall=self.clock()
            mono=self.monotonic()
            if type(wall) is not int or wall<=0 or type(mono) is not int or mono<0:
                raise ValueError("INVALID_HEARTBEAT_CLOCK")
            if self.last_monotonic is not None and mono<self.last_monotonic:
                raise ValueError("MONOTONIC_CLOCK_REGRESSION")
            data=dict(version=1,status="INFORMATIONAL_ONLY",run_id=self.run_id,
                      pid=self.pid,sequence=self.sequence+1,phase=phase,index=index,
                      wall_ns=wall,monotonic_ns=mono,
                      authorizes_collection=False,authorizes_trades=False,
                      authorizes_learning=False,coverage_certified=False,
                      evaluation_sealed=True)
            atomic_json(self.path,data)
            self.sequence+=1
            self.last_monotonic=mono
            self.closed=phase in ("STOPPED","FINISHED")
            return data
