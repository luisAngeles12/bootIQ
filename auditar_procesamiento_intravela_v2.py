"""Offline per-record processing diagnostics; not detector readiness."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from almacenar_intravela_v2 import verify, open_segment

def stats(values):
    if not values:
        return None
    v=sorted(values)
    def percentile(p):
        return v[max(0,(len(v)*p+99)//100-1)]/1e6
    return dict(n=len(v),min_ms=v[0]/1e6,mean_ms=sum(v)/len(v)/1e6,
                p50_ms=percentile(50),p95_ms=percentile(95),
                p99_ms=percentile(99),max_ms=v[-1]/1e6,
                over_1000ms=sum(x>10**9 for x in v))

def summarize(rows, *, high_resolution=False):
    field="processing_perf" if high_resolution else "processing"
    def bucket():
        return dict(records=0,missing=0,queue=[],normalize=[],total=[])
    total=bucket()
    groups=defaultdict(bucket)
    for r in rows:
        group=groups[r["asset"] or "timeSync"]
        for b in (total,group):
            b["records"]+=1
        if field not in r:
            for b in (total,group):
                b["missing"]+=1
            continue
        p=r[field]
        keys={"dequeued_ns","normalized_ns","received_ns"} if high_resolution else {"dequeued_ns","normalized_ns"}
        t=p.get("received_ns") if high_resolution and isinstance(p,dict) else r["monotonic_ns"]
        if (not isinstance(p,dict) or set(p)!=keys
            or any(type(x) is not int for x in p.values())
            or type(t) is not int or not 0<=t<=p["dequeued_ns"]<=p["normalized_ns"]):
            raise ValueError("INVALID_PROCESSING_ORDER")
        q=p["dequeued_ns"]-t
        n=p["normalized_ns"]-p["dequeued_ns"]
        for b in (total,group):
            b["queue"].append(q)
            b["normalize"].append(n)
            b["total"].append(q+n)
    def report(b):
        return dict(records=b["records"],missing_processing=b["missing"],
                    instrumented=b["records"]-b["missing"],
                    queue_wait=stats(b["queue"]),normalization=stats(b["normalize"]),
                    receipt_to_normalized=stats(b["total"]))
    return dict(total=report(total),streams={k:report(v) for k,v in sorted(groups.items())})

def audit(path, *, high_resolution=False):
    path=Path(path)
    m=verify(path)
    def rows():
        for s in m["segments"]:
            with open_segment(path/s["file"],"rt") as f:
                for line in f:
                    yield json.loads(line)
    return dict(session=m["session"],status="DEVELOPMENT_ONLY",clock="perf_counter_ns" if high_resolution else "monotonic_ns",
                **summarize(rows(),high_resolution=high_resolution),
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                limitations=["Monotonic local durations only; no network latency",
                             "Normalization completion precedes annotation and storage",
                             "No detector readiness or execution certification",
                             "Legacy missing metadata is not imputed",
                             "Percentiles use nearest rank"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    p.add_argument("--high-resolution",action="store_true")
    args=p.parse_args()
    print(json.dumps(audit(args.session,high_resolution=args.high_resolution),indent=2,allow_nan=False))
