"""Causal startup/stability characterization. Descriptive development only.

Historical Quality flags remain unchanged. No authorization or data filtering.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from almacenar_intravela_v2 import verify, open_segment
from calidad_temporal_intravela_v2 import NS, GAP_NS, CLOCK_STEP_NS

ASSETS = ("AUDUSD-OTC", "EURUSD-OTC", "GBPUSD-OTC", "USDINR-OTC", "USDJPY-OTC")
STREAMS = (*ASSETS, "timeSync")
BLOCK_NS = 30 * NS
MIN_RECORDS = 10
MAX_WALL_EVENT_NS = 2 * NS
REQUIRED_BLOCKS = 3

class StartupDiagnostic:
    """One pass; a block is evaluated only when a subsequent receipt closes it."""

    def __init__(self, streams=STREAMS):
        self.streams = tuple(streams)
        if not self.streams or len(set(self.streams)) != len(self.streams):
            raise ValueError("INVALID_EXPECTED_STREAMS")
        self.session = self.last = self.origin = None
        self.index = self.streak = self.records = 0
        self.last_stream = {}
        self.units = {}
        self.blocks = []
        self.skipped_empty_blocks = 0
        self.first = None
        self.reset_block()

    def reset_block(self):
        self.counts = Counter()
        self.max_abs_offset = {}
        self.faults = Counter()

    def close_block(self, observed):
        end = self.origin + (self.index + 1) * BLOCK_NS
        reasons = Counter(self.faults)
        for stream in self.streams:
            if self.counts[stream] < MIN_RECORDS:
                reasons["INSUFFICIENT_STREAM_RECORDS:" + stream] += 1
            if stream not in self.last_stream or end-self.last_stream[stream] > GAP_NS:
                reasons["STREAM_STALE_AT_BOUNDARY:" + stream] += 1
        self.streak = min(REQUIRED_BLOCKS, self.streak + 1) if not reasons else 0
        stable = self.streak == REQUIRED_BLOCKS
        block = dict(index=self.index, end_elapsed_ns=end-self.origin,
                     observed_elapsed_ns=observed["monotonic_ns"]-self.origin,
                     confirmation_sequence=observed["sequence"],
                     counts=dict(self.counts), max_abs_wall_event_ns=self.max_abs_offset,
                     reasons=dict(reasons), consecutive_consistent_blocks=self.streak,
                     status="STABILITY_OBSERVED" if stable else
                     ("CONSISTENT_BLOCK" if not reasons else "UNSTABLE_BLOCK"))
        if stable and self.first is None:
            self.first = dict(sequence=observed["sequence"], elapsed_ns=block["observed_elapsed_ns"])
        self.blocks.append(block)
        self.reset_block()

    def add(self, row):
        session, seq, mono, wall = (row[k] for k in ("session","sequence","monotonic_ns","receive_ns"))
        if (not isinstance(session,str) or not session
                or any(type(n) is not int or n<0 for n in (seq,mono,wall)) or seq==0):
            raise ValueError("INVALID_RECEIPT")
        if self.session is None:
            self.session, self.origin = session, mono
        if session != self.session or (self.last and (seq<=self.last[0] or mono<self.last[1])):
            raise ValueError("INVALID_CAUSAL_ORDER")
        key = row["asset"] or "timeSync"
        if key not in self.streams or (row["asset"] is None)!=(row["channel"]=="timeSync"):
            raise ValueError("UNEXPECTED_STREAM")
        if (row["channel"]=="timeSync")!=(key=="timeSync") or (key!="timeSync" and row["channel"]!="candles-generated"):
            raise ValueError("UNEXPECTED_CHANNEL")
        # Faults on the receipt that closes a block are already known, so
        # they must prevent confirming a new stable state at that receipt.
        cross_faults = []
        if self.last:
            _, pm, pw = self.last
            if mono-pm>GAP_NS:
                cross_faults.append("GLOBAL_GAP")
            if abs((wall-pw)-(mono-pm))>CLOCK_STEP_NS:
                cross_faults.append("LOCAL_CLOCK_STEP")
        current_index = (mono-self.origin)//BLOCK_NS
        prev=self.last_stream.get(key)
        if prev is None:
            prev=self.origin + current_index*BLOCK_NS
        if mono-prev>GAP_NS:
            cross_faults.append("STREAM_GAP:"+key)
        q=row["quality"]
        event=q["event_ns_candidate"]
        unit=q["timestamp_unit_candidate"]
        offset=None
        if type(event) is not int or event<=0 or unit not in ("ns","ms","s","us"):
            cross_faults.append("UNRESOLVED_TIMESTAMP:"+key)
        else:
            before=self.units.setdefault(key,unit)
            if before!=unit:
                cross_faults.append("UNIT_CHANGED:"+key)
            offset=abs(wall-event)
            if offset>MAX_WALL_EVENT_NS:
                cross_faults.append("WALL_EVENT_DISAGREEMENT:"+key)
        if q["duplicate_in_cache"] is not False:
            cross_faults.append("DUPLICATE_OR_UNKNOWN:"+key)
        if q["out_of_order"] is not False:
            cross_faults.append("OUT_OF_ORDER_OR_UNKNOWN:"+key)
        if current_index>self.index:
            # Check the confirmation receipt too; its faults cannot certify
            # the preceding block. Do not include its counts in that block.
            self.faults.update(cross_faults)
            self.close_block(row)
            skipped=current_index-self.index-1
            if skipped:
                self.skipped_empty_blocks += skipped
                self.streak = 0
            self.index=current_index
        self.faults.update(cross_faults)
        self.last_stream[key]=mono
        self.counts[key]+=1
        if offset is not None:
            self.max_abs_offset[key]=max(offset,self.max_abs_offset.get(key,0))
        self.last=(seq,mono,wall)
        self.records+=1

    def receipt_status(self):
        """State after the last observed receipt only, never future block closure."""
        if (self.last is None or not self.blocks or self.streak!=REQUIRED_BLOCKS
                or self.blocks[-1]["status"]!="STABILITY_OBSERVED" or self.faults):
            return "NOT_CONFIRMED"
        if any(key not in self.last_stream or self.last[1]-self.last_stream[key]>GAP_NS
               for key in self.streams):
            return "NOT_CONFIRMED"
        return "STABILITY_OBSERVED"

    def report(self, *, include_blocks=True):
        counts=Counter(b["status"] for b in self.blocks)
        faults=Counter()
        for b in self.blocks:
            faults.update(b["reasons"])
        stale = [key for key in self.streams
                 if self.last is None or key not in self.last_stream
                 or self.last[1]-self.last_stream[key]>GAP_NS]
        span = self.last[1]-self.origin if self.last is not None else 0
        last_status = self.blocks[-1]["status"] if self.blocks else None
        result=dict(session=self.session, records=self.records,
                    receipt_span_ns=span,last_closed_status=last_status,
                    unfinished_block_faults=dict(self.faults),
                    streams_stale_at_last_receipt=stale,
                    terminal_status=self.receipt_status(),
                    status="DEVELOPMENT_STARTUP_DIAGNOSTIC_ONLY",
                    authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                    policy=dict(block_ns=BLOCK_NS,min_records_per_stream=MIN_RECORDS,
                                max_wall_event_ns=MAX_WALL_EVENT_NS,gap_ns=GAP_NS,
                                clock_step_ns=CLOCK_STEP_NS,required_blocks=REQUIRED_BLOCKS,
                                expected_streams=list(self.streams)),
                    first_stability_observation=self.first,
                    counts=dict(counts), block_fault_occurrences=dict(faults),
                    skipped_empty_blocks=self.skipped_empty_blocks,
                    unfinished_block_records=sum(self.counts.values()),
                    limitations=["Experimental wall/event agreement, not network latency or absolute freshness",
                                 "First stable observation does not authorize or reclassify any record",
                                 "Blocks only closed by subsequent observed receipts; final partial block is never promoted",
                                 "Existing Quality flags and evaluation seal remain unchanged",
                                 "Boundary faults may appear in both adjacent blocks; not unique fault counts",
                                 "Terminal status describes the last receipt, not the current connection or future session"])
        if include_blocks:
            result["blocks"]=self.blocks
        return result

def audit(path, expected_sha):
    path=Path(path)
    raw=(path/"manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha:
        raise ValueError("DEVELOPMENT_MANIFEST_HASH_MISMATCH")
    m=verify(path)
    if (m.get("status")!="DEVELOPMENT_ONLY" or m.get("capture_state")!="COMPLETE"
            or m.get("evaluation_sealed") is not True or m.get("authorizes_trades") is not False
            or m.get("authorizes_learning") is not False):
        raise ValueError("UNSAFE_CAPTURE")
    engine=StartupDiagnostic()
    for segment in m["segments"]:
        with open_segment(path/segment["file"],"rt") as f:
            for line in f:
                engine.add(json.loads(line))
    if engine.records!=m["records"] or (path/"manifest.json").read_bytes()!=raw:
        raise ValueError("CAPTURE_CHANGED")
    return dict(manifest_sha256=expected_sha,**engine.report())

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    p.add_argument("--development-sha",required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.session,a.development_sha),indent=2,allow_nan=False))
