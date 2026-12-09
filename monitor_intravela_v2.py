"""Bounded passive process monitor; no broker requests."""
import time
from threading import Thread, Event

class Monitor:
    def __init__(self,timing,interval=.1):
        if type(interval) not in (int,float) or not .01<=interval<=1:
            raise ValueError("INVALID_MONITOR_INTERVAL")
        self.timing=timing
        self.interval=interval
        self.period_ns=int(interval*1e9)
        self.stop=Event()
        self.ready=Event()
        self.error=None
        self.samples=0
        self.cpu_ns=0
        self.elapsed_ns=0
        self.thread=Thread(target=self._run,daemon=True)

    def start(self):
        self.thread.start()
        if not self.ready.wait(5):
            self.stop.set()
            raise RuntimeError("MONITOR_START_TIMEOUT")

    def _run(self):
        try:
            start=time.perf_counter_ns()
            previous=start
            cpu=time.process_time_ns()
            self.ready.set()
            while not self.stop.wait(self.interval):
                now=time.perf_counter_ns()
                expected=previous+self.period_ns
                self.timing.observe("monitor_interval",previous,now)
                self.timing.observe("monitor_schedule_late",expected,max(expected,now))
                self.samples+=1
                previous=now
            self.elapsed_ns=time.perf_counter_ns()-start
            self.cpu_ns=time.process_time_ns()-cpu
        except Exception as exc:
            self.error=type(exc).__name__
        finally:
            self.ready.set()

    def finish(self):
        self.stop.set()
        self.thread.join(5)
        if self.thread.is_alive():
            raise RuntimeError("MONITOR_STOP_TIMEOUT")
        return dict(samples=self.samples,interval_seconds=self.interval,
                    elapsed_seconds=self.elapsed_ns/1e9,cpu_seconds=self.cpu_ns/1e9,
                    cpu_percent_one_core=100*self.cpu_ns/self.elapsed_ns if self.elapsed_ns else None,
                    error=self.error,
                    limitations=["Same process, separate thread; not independent of GIL or OS scheduling",
                                 "CPU percentage may exceed 100 on multiple cores",
                                 "Scheduler delay does not identify network or server causes"])
