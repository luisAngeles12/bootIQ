"""Bounded diagnostic timing, no message contents or trading decisions."""
from threading import Lock
from collections import defaultdict

LIMITS_MS=(.1,.5,1,5,10,50,100,250,500,1000,5000,10000)
LIMITS_NS=tuple(int(x*1000000) for x in LIMITS_MS)

class Timing:
    def __init__(self):
        self.lock=Lock()
        self.data={}
        self.last_entry=None

    def observe(self,name,start,end,sequence=None):
        if end<start:
            raise ValueError("TIMING_REGRESSION")
        elapsed=end-start
        with self.lock:
            d=self.data.setdefault(name,dict(count=0,total_ns=0,max_ns=0,
                       buckets=[0]*(len(LIMITS_NS)+1),slow=[],
                       slow_count=0))
            d["count"]+=1
            d["total_ns"]+=elapsed
            d["max_ns"]=max(d["max_ns"],elapsed)
            i=next((i for i,b in enumerate(LIMITS_NS) if elapsed<=b),len(LIMITS_NS))
            d["buckets"][i]+=1
            if elapsed>1000000000:
                d["slow_count"]+=1
                if len(d["slow"])<128:
                    d["slow"].append(dict(start_ns=start,end_ns=end,sequence=sequence))

    def entry(self,now):
        with self.lock:
            prior=self.last_entry
            self.last_entry=now
        if prior is not None:
            self.observe("callback_entry_gap",prior,now)

    def report(self):
        with self.lock:
            return {k:dict(count=d["count"],mean_ms=d["total_ns"]/d["count"]/1e6,
                       max_ms=d["max_ns"]/1e6,bucket_upper_ms=list(LIMITS_MS)+[None],
                       bucket_counts=list(d["buckets"]),slow_count=d["slow_count"],
                       slow_samples=list(d["slow"]),slow_samples_truncated=d["slow_count"]>len(d["slow"]))
                    for k,d in sorted(self.data.items())}
