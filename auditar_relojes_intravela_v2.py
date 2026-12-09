"""Offline clock comparison, descriptive only. No clock synchronization inference."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from math import ceil
from almacenar_intravela_v2 import verify,open_segment

NS=10**9

def summarize(values):
    a=sorted(values)
    if not a:
        return dict(n=0,min=None,p50=None,p95=None,max=None)
    return dict(n=len(a),min=a[0]/NS,p50=a[ceil(.5*len(a))-1]/NS,
                p95=a[ceil(.95*len(a))-1]/NS,max=a[-1]/NS)

def analyze(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r["asset"] or "timeSync"].append(r)
    result={}
    for key,rs in sorted(groups.items()):
        base=None
        prev=None
        relative=[]
        wall=[]
        changes=[]
        recoveries=[]
        unresolved=0
        for r in rs:
            q=r["quality"]
            e=q["event_ns_candidate"]
            m=r["monotonic_ns"]
            w=r["receive_ns"]
            if e is None:
                unresolved+=1
                prev=None
                continue
            unit=q["timestamp_unit_candidate"]
            if base is None:
                base=(m,e,w,unit)
            if unit!=base[3]:
                unresolved+=1
                prev=None
                continue
            d=(m-base[0])-(e-base[1])
            relative.append(d)
            wall.append((w-base[2])-(m-base[0]))
            if prev is not None:
                pm,pe,pd=prev
                if m<pm:
                    raise ValueError("MONOTONIC_REGRESSION")
                delta=d-pd
                changes.append(delta)
                if m-pm>5*NS:
                    recoveries.append(dict(index=len(relative)-1,pre_ns=pd,post_ns=d,
                                           receipt_gap_ns=m-pm,server_gap_ns=e-pe))
            prev=(m,e,d)
        events=[]
        for j,g in enumerate(recoveries):
            i=g["index"]
            end=recoveries[j+1]["index"] if j+1<len(recoveries) else len(relative)
            subsequent=relative[i:end]
            # Recovery means returning to the pre-gap relative offset, not zero latency.
            recovered=next((k for k,v in enumerate(subsequent) if v<=g["pre_ns"]),None)
            events.append(dict(receipt_gap_seconds=g["receipt_gap_ns"]/NS,
                               server_gap_seconds=g["server_gap_ns"]/NS,
                               relative_jump_seconds=(g["post_ns"]-g["pre_ns"])/NS,
                               recovery_observed=recovered is not None,
                               records_to_recovery=recovered,
                               best_relative_change_seconds=(min(subsequent)-g["pre_ns"])/NS))
        result[key]=dict(records=len(rs),unresolved_or_unit_change=unresolved,
                         relative_offset_seconds=summarize(relative),
                         final_relative_offset_seconds=relative[-1]/NS if relative else None,
                         wall_minus_monotonic_change_seconds=summarize(wall),
                         adjacent_relative_change_seconds=summarize(changes),
                         gaps=len(events),recovered_before_next_gap=sum(x["recovery_observed"] for x in events),
                         gap_details=events)
    return result

def audit(path):
    path=Path(path)
    m=verify(path)
    rows=[]
    for s in m["segments"]:
        with open_segment(path/s["file"],"rt") as f:
            rows.extend(json.loads(line) for line in f)
    return dict(session=m["session"],status="DEVELOPMENT_ONLY",groups=analyze(rows),
                authorizes_trades=False,authorizes_learning=False,
                limitations=["Relative offset anchored to first usable observation per stream",
                             "Recovery measured before next observed per-stream gap over five seconds",
                             "Clock semantics and absolute latency are not established"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    a=p.parse_args()
    r=audit(a.session)
    for g in r["groups"].values():
        g.pop("gap_details")
    print(json.dumps(r,indent=2,allow_nan=False))
