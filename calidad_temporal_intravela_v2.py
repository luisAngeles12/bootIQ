"""Causal diagnostic flags only; no trading, learning or freshness certification."""
import argparse
import json
from collections import Counter
from pathlib import Path
from almacenar_intravela_v2 import verify,open_segment

NS=10**9
GAP_NS=5*NS
OFFSET_NS=NS
CLOCK_STEP_NS=100_000_000
RECOVERY_RECORDS=5

class Quality:
    def __init__(self):
        self.session=None
        self.last=None
        self.streams={}
        self.counts=Counter()
        self.reasons=Counter()

    def add(self,r):
        session=r["session"]
        seq,m,w=r["sequence"],r["monotonic_ns"],r["receive_ns"]
        if self.session is None:
            self.session=session
        if session!=self.session or (self.last and (seq<=self.last[0] or m<self.last[1])):
            raise ValueError("INVALID_CAUSAL_ORDER")
        reasons=[]
        if self.last:
            _,pm,pw=self.last
            if m-pm>GAP_NS:
                reasons.append("GLOBAL_GAP")
                for state in self.streams.values():
                    state["streak"]=0
            if abs((w-pw)-(m-pm))>CLOCK_STEP_NS:
                reasons.append("LOCAL_CLOCK_STEP")
                for state in self.streams.values():
                    state["streak"]=0
        self.last=(seq,m,w)
        key=r["asset"] or "timeSync"
        q=r["quality"]
        e=q["event_ns_candidate"]
        unit=q["timestamp_unit_candidate"]
        state=self.streams.setdefault(key,dict(base=None,last=None,streak=0))
        if state["last"] is not None and m-state["last"]>GAP_NS:
            reasons.append("STREAM_GAP")
        state["last"]=m
        relative=None
        if e is None or unit is None:
            reasons.append("UNRESOLVED_TIMESTAMP")
        else:
            if state["base"] is None:
                state["base"]=(m,e,unit)
            bm,be,bu=state["base"]
            if unit!=bu:
                reasons.append("UNIT_CHANGED")
            else:
                relative=(m-bm)-(e-be)
                if abs(relative)>OFFSET_NS:
                    reasons.append("RELATIVE_OFFSET")
        if q["duplicate_in_cache"]:
            reasons.append("DUPLICATE")
        if q["out_of_order"]:
            reasons.append("OUT_OF_ORDER")
        if reasons:
            state["streak"]=0
        else:
            state["streak"]=min(RECOVERY_RECORDS,state["streak"]+1)
        if state["streak"]<RECOVERY_RECORDS:
            reasons.append("WARMUP_OR_RECOVERY")
        status="FLAGGED" if reasons else "NO_DIAGNOSTIC_FLAG"
        self.counts[status]+=1
        self.reasons.update(reasons)
        return dict(sequence=seq,stream=key,status=status,reasons=reasons,
                    relative_offset_ns=relative,consecutive_consistent=state["streak"])

def audit(path):
    path=Path(path)
    m=verify(path)
    quality=Quality()
    streams={}
    for s in m["segments"]:
        with open_segment(path/s["file"],"rt") as f:
            for line in f:
                result=quality.add(json.loads(line))
                streams.setdefault(result["stream"],Counter())[result["status"]]+=1
    return dict(session=m["session"],records=m["records"],status="DEVELOPMENT_ONLY",
                counts=dict(quality.counts),reasons=dict(quality.reasons),
                streams={k:dict(v) for k,v in sorted(streams.items())},
                policy=dict(gap_seconds=5,relative_offset_seconds=1,
                            local_clock_step_ms=100,recovery_records=RECOVERY_RECORDS),
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                limitations=["Experimental descriptive policy, not frozen for independent evaluation",
                             "Relative offsets do not establish absolute freshness",
                             "No flag does not certify tick completeness",
                             "No retroactive relabeling or deletion"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    print(json.dumps(audit(p.parse_args().session),indent=2,allow_nan=False))
