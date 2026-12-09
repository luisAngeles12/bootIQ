"""Offline pause correlation. No causal attribution or latency inference."""
import argparse
import json
from bisect import bisect_right,bisect_left
from collections import defaultdict
from pathlib import Path
from almacenar_intravela_v2 import verify,open_segment

NS=10**9

def correlate(rows,threshold=5):
    if type(threshold) is not int or threshold<1:
        raise ValueError("INVALID_THRESHOLD")
    rows=list(rows)
    times=[r["monotonic_ns"] for r in rows]
    if any(b<a for a,b in zip(times,times[1:])):
        raise ValueError("MONOTONIC_REGRESSION")
    groups=defaultdict(list)
    for r in rows:
        groups[r["asset"] or "timeSync"].append(r)
    indexes={k:[r["monotonic_ns"] for r in v] for k,v in groups.items()}
    pauses=[]
    for a,b in zip(times,times[1:]):
        if b-a<=threshold*NS:
            continue
        streams={}
        for k,v in sorted(groups.items()):
            ts=indexes[k]
            i=bisect_right(ts,a)-1
            j=bisect_left(ts,b)
            if i<0 or j>=len(v):
                streams[k]=None
                continue
            x,y=v[i],v[j]
            recv=y["monotonic_ns"]-x["monotonic_ns"]
            q1,q2=x["quality"],y["quality"]
            e1,e2=q1["event_ns_candidate"],q2["event_ns_candidate"]
            compatible=(e1 is not None and e2 is not None and
                        q1["timestamp_unit_candidate"]==q2["timestamp_unit_candidate"])
            delta=e2-e1 if compatible else None
            streams[k]=dict(receipt_gap_seconds=recv/NS,
                            server_gap_seconds=delta/NS if delta is not None else None,
                            receipt_minus_server_seconds=(recv-delta)/NS if delta is not None else None,
                            before_sequence=x["sequence"],after_sequence=y["sequence"])
        pauses.append(dict(start_offset_seconds=(a-times[0])/NS,
                           end_offset_seconds=(b-times[0])/NS,
                           gap_seconds=(b-a)/NS,streams=streams,
                           bracketed_streams=sum(v is not None for v in streams.values())))
    return dict(records=len(rows),threshold_seconds=threshold,stream_count=len(groups),
                pauses=len(pauses),total_pause_seconds=sum(p["gap_seconds"] for p in pauses),
                all_observed_streams_bracketed=sum(p["bracketed_streams"]==len(groups) for p in pauses),
                details=pauses)

def audit(path):
    path=Path(path)
    m=verify(path)
    rows=[]
    for s in m["segments"]:
        with open_segment(path/s["file"],"rt") as f:
            rows.extend(json.loads(line) for line in f)
    return dict(session=m["session"],status="DEVELOPMENT_ONLY",**correlate(rows),
                authorizes_trades=False,authorizes_learning=False,
                limitations=["Only stored messages are observed; unrelated frames may arrive during pauses",
                             "Bracketing does not establish identical per-stream gap boundaries",
                             "Server and receipt interval differences are not network latency or causal attribution"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    r=audit(p.parse_args().session)
    # Compact console output; preserve full detail separately if requested.
    details=r.pop("details")
    print(json.dumps(r,indent=2,allow_nan=False))
    for p in details:
        print(json.dumps(p,separators=(",",":"),allow_nan=False))
