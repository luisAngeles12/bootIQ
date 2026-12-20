"""Offline comparison of signed wall/event disagreement across receipt streams.

Descriptive only; no corrected timestamps, latency estimates, filtering or authorization.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median_low

from almacenar_intravela_v2 import verify, open_segment
from diagnosticar_arranque_intravela_v2 import (
    STREAMS, NS, MAX_WALL_EVENT_NS, CLOCK_STEP_NS, GAP_NS,
)

BIN_NS = 5 * NS
MIN_PER_STREAM = 2

class OffsetDiagnostic:
    def __init__(self):
        self.session = self.origin = self.last = None
        self.index = 0
        self.records = 0
        self.offsets = defaultdict(list)
        self.stream_counts = {s: Counter() for s in STREAMS}
        self.bins = []
        self.skipped_bins = 0
        self.clock_steps = self.global_gaps = 0
        self.bin_steps = self.bin_gaps = 0

    def close(self):
        medians = {s: median_low(v) for s,v in self.offsets.items() if len(v)>=MIN_PER_STREAM}
        signs = {s: (1 if v>MAX_WALL_EVENT_NS else -1 if v<-MAX_WALL_EVENT_NS else 0)
                 for s,v in medians.items()}
        if len(signs)!=len(STREAMS):
            status="INSUFFICIENT_STREAM_COVERAGE"
        elif all(v==1 for v in signs.values()):
            status="COMMON_POSITIVE"
        elif all(v==-1 for v in signs.values()):
            status="COMMON_NEGATIVE"
        elif not any(signs.values()):
            status="MEDIANS_WITHIN_BAND"
        else:
            status="DIVERGENT_OR_PARTIAL"
        self.bins.append(dict(index=self.index, status=status, signed_median_ns=medians,
                              valid_counts={s:len(self.offsets[s]) for s in STREAMS},
                              local_clock_steps=self.bin_steps,global_gaps=self.bin_gaps))
        self.offsets.clear()
        self.bin_steps=self.bin_gaps=0

    def add(self,row):
        session,seq,mono,wall=(row[k] for k in ("session","sequence","monotonic_ns","receive_ns"))
        if not isinstance(session,str) or not session or any(type(x) is not int or x<0 for x in (seq,mono,wall)) or seq==0:
            raise ValueError("INVALID_RECEIPT")
        if self.session is None:
            self.session,self.origin=session,mono
        if session!=self.session or (self.last and (seq<=self.last[0] or mono<self.last[1])):
            raise ValueError("INVALID_CAUSAL_ORDER")
        stream=row["asset"] if row["asset"] is not None else "timeSync"
        if stream not in STREAMS or (stream=="timeSync")!=(row["asset"] is None) or row["channel"]!=("timeSync" if row["asset"] is None else "candles-generated"):
            raise ValueError("INVALID_STREAM")
        idx=(mono-self.origin)//BIN_NS
        if idx>self.index:
            self.close()
            self.skipped_bins+=idx-self.index-1
            self.index=idx
        if self.last:
            _,pm,pw=self.last
            if abs((wall-pw)-(mono-pm))>CLOCK_STEP_NS:
                self.clock_steps+=1
                self.bin_steps+=1
            if mono-pm>GAP_NS:
                self.global_gaps+=1
                self.bin_gaps+=1
        self.last=(seq,mono,wall)
        self.records+=1
        q=row["quality"]
        event=q["event_ns_candidate"]
        c=self.stream_counts[stream]
        c["records"]+=1
        if (type(event) is not int or event<=0 or q["timestamp_unit_candidate"] not in ("s","ms","us","ns")
                or q["duplicate_in_cache"] is not False or q["out_of_order"] is not False):
            c["excluded_unresolved_or_flagged"]+=1
            return
        offset=wall-event
        c["positive_outside_band" if offset>MAX_WALL_EVENT_NS else
          "negative_outside_band" if offset<-MAX_WALL_EVENT_NS else "within_band"]+=1
        self.offsets[stream].append(offset)

    def report(self,include_bins=False):
        # Last partial interval is never classified as a completed bin.
        counts=Counter(b["status"] for b in self.bins)
        report=dict(status="DEVELOPMENT_OFFSET_DIAGNOSTIC_ONLY",session=self.session,
                    records=self.records,bin_ns=BIN_NS,min_records_per_stream=MIN_PER_STREAM,
                    band_ns=MAX_WALL_EVENT_NS,closed_bin_counts=dict(counts),
                    skipped_empty_bins=self.skipped_bins,local_clock_steps=self.clock_steps,
                    global_gaps=self.global_gaps,
                    streams={s:dict(c) for s,c in self.stream_counts.items()},
                    unfinished_bin_valid_records=sum(map(len,self.offsets.values())),
                    authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                    limitations=["Signed difference is local wall time minus event candidate; not one-way latency",
                                 "Common direction does not establish common cause or clock accuracy",
                                 "Receipt-aligned bin medians can conceal bursts; record counts are separate",
                                 "This report never changes timestamps, startup policy or signals"])
        if include_bins:
            report["bins"]=self.bins
        return report

def audit(path,expected_sha):
    path=Path(path)
    raw=(path/"manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha:
        raise ValueError("DEVELOPMENT_MANIFEST_HASH_MISMATCH")
    m=verify(path)
    engine=OffsetDiagnostic()
    for seg in m["segments"]:
        with open_segment(path/seg["file"],"rt") as f:
            for line in f:
                engine.add(json.loads(line))
    if engine.session!=m["session"] or engine.records!=m["records"] or (path/"manifest.json").read_bytes()!=raw:
        raise ValueError("CAPTURE_CHANGED")
    return dict(manifest_sha256=expected_sha,**engine.report(include_bins=True))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    p.add_argument("--development-sha",required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.session,a.development_sha),indent=2,allow_nan=False))
