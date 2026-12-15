"""Development-only streaming annotations; no trading or label generation."""
from collections import OrderedDict, Counter
from copy import deepcopy
from esquema_intravela_v2 import canonical, VERSION, MIN_RECEIVE_NS
import hashlib

UNITS={"s":10**9,"ms":10**6,"us":10**3,"ns":1}
CLOCK_TOLERANCE_NS=300*10**9

def timestamp(raw,receive_ns):
    # Integer arithmetic preserves precision. Plausibility is not synchronization.
    if type(raw) is not int or raw<=0:
        return None,None
    matches=[(u,raw*f) for u,f in UNITS.items()
             if abs(raw*f-receive_ns)<=CLOCK_TOLERANCE_NS]
    return matches[0] if len(matches)==1 else (None,None)

class Annotator:
    def __init__(self,session,capacity=100000):
        if not isinstance(session,str) or not session or type(capacity) is not int or capacity<1:
            raise ValueError("INVALID_ANNOTATOR")
        self.session=session
        self.capacity=capacity
        self.seen=OrderedDict()
        self.latest={}
        self.last_sequence=0
        self.last_monotonic=None
        self.counts=Counter()

    def add(self,row):
        r=deepcopy(row)
        r["quality"]=self._quality(r)
        return r

    def verify_quality(self,row,expected):
        """Recompute quality from a decoded JSON row without copying its payload."""
        if self._quality(row)!=expected:
            raise ValueError("ANNOTATION_MISMATCH")

    def _quality(self,r):
        if r["schema"]!=VERSION or r["status"]!="DEVELOPMENT_ONLY" or r["session"]!=self.session:
            raise ValueError("INVALID_SESSION")
        seq,mono,recv=r["sequence"],r["monotonic_ns"],r["receive_ns"]
        if type(seq) is not int or seq<=self.last_sequence or type(mono) is not int or mono<0 or (self.last_monotonic is not None and mono<self.last_monotonic) or type(recv) is not int or recv<MIN_RECEIVE_NS:
            raise ValueError("INVALID_RECEIVE_ORDER")
        # Optional research metadata; legacy captures remain readable.
        if "processing" in r:
            p=r["processing"]
            if (not isinstance(p,dict) or set(p)!={"dequeued_ns","normalized_ns"}
                or any(type(v) is not int for v in p.values())
                or not mono<=p["dequeued_ns"]<=p["normalized_ns"]):
                raise ValueError("INVALID_PROCESSING_ORDER")
        if "processing_perf" in r:
            p=r["processing_perf"]
            if (not isinstance(p,dict) or set(p)!={"received_ns","dequeued_ns","normalized_ns"}
                or any(type(v) is not int for v in p.values())
                or not 0<=p["received_ns"]<=p["dequeued_ns"]<=p["normalized_ns"]):
                raise ValueError("INVALID_PROCESSING_PERF_ORDER")
        channel,asset,payload=r["channel"],r["asset"],r["payload"]
        if channel not in ("candles-generated","timeSync"):
            raise ValueError("INVALID_CHANNEL")
        if (channel=="timeSync")!=(asset is None):
            raise ValueError("INVALID_ASSET")
        digest=hashlib.sha256(canonical(dict(channel=channel,asset=asset,payload=payload))).hexdigest()
        if digest!=r["event_sha256"]:
            raise ValueError("EVENT_HASH_MISMATCH")
        raw=payload["at"] if channel=="candles-generated" else payload["server_time_raw"]
        unit,ns=timestamp(raw,recv)
        key=(channel,asset)
        previous=self.latest.get(key)
        first=self.seen.get(digest)
        duplicate=first is not None
        out_of_order=ns is not None and previous is not None and ns<previous
        same_time=ns is not None and ns==previous
        quality=dict(timestamp_unit_candidate=unit,event_ns_candidate=ns,
                          clock_difference_ns=recv-ns if ns is not None else None,
                          duplicate_in_cache=duplicate,duplicate_of_sequence=first,
                          out_of_order=out_of_order,same_as_highwater_timestamp=same_time)
        if duplicate:
            self.seen.move_to_end(digest)
        else:
            self.seen[digest]=seq
            if len(self.seen)>self.capacity:
                self.seen.popitem(last=False)
                self.counts["cache_evictions"]+=1
        if ns is not None:
            self.latest[key]=ns if previous is None else max(ns,previous)
        self.last_sequence=seq
        self.last_monotonic=mono
        self.counts["records"]+=1
        self.counts["duplicate_in_cache"]+=duplicate
        self.counts["out_of_order"]+=out_of_order
        self.counts["unresolved_timestamp"]+=unit is None
        self.counts["unit:"+channel+":"+str(unit)]+=1
        return quality

    def report(self):
        return dict(session=self.session,capacity=self.capacity,counts=dict(self.counts),
                    deduplication_scope="bounded session cache; no records removed",
                    timestamp_status="plausibility only; not verified latency",
                    authorizes_trades=False,authorizes_learning=False)
