"""Offline descriptive continuity audit; gaps are not proof of missing ticks."""
import argparse
import json
from pathlib import Path
from math import ceil
from collections import defaultdict
from almacenar_intravela_v2 import verify,open_segment

def intervals(values):
    gaps=[b-a for a,b in zip(values,values[1:])]
    if any(g<0 for g in gaps):
        raise ValueError("MONOTONIC_REGRESSION")
    ordered=sorted(gaps)
    def q(p):
        return round(ordered[ceil(p*len(ordered))-1]/1e9,6) if ordered else None
    return dict(records=len(values),span_seconds=(values[-1]-values[0])/1e9 if values else None,
                intervals=len(gaps),p50_seconds=q(.5),p95_seconds=q(.95),p99_seconds=q(.99),
                max_seconds=q(1),over_1s=sum(g>10**9 for g in gaps),
                over_5s=sum(g>5*10**9 for g in gaps),over_10s=sum(g>10*10**9 for g in gaps))

def audit(path):
    path=Path(path)
    m=verify(path)
    groups=defaultdict(list)
    all_times=[]
    wall_regressions=0
    last_wall=None
    first_wall=None
    for s in m["segments"]:
        with open_segment(path/s["file"],"rt") as f:
            for line in f:
                r=json.loads(line)
                mono=r["monotonic_ns"]
                wall=r["receive_ns"]
                if first_wall is None:
                    first_wall=wall
                if last_wall is not None and wall<last_wall:
                    wall_regressions+=1
                last_wall=wall
                all_times.append(mono)
                groups[r["asset"] or "timeSync"].append(mono)
    return dict(session=m["session"],status="DEVELOPMENT_ONLY",
                overall=intervals(all_times),groups={k:intervals(v) for k,v in sorted(groups.items())},
                first_receive_ns=first_wall,last_receive_ns=last_wall,wall_regressions=wall_regressions,
                authorizes_trades=False,authorizes_learning=False,
                limitations=["Observed receipt intervals only; no upstream completeness guarantee",
                             "First and last receipt do not establish requested capture boundaries",
                             "Thresholds are descriptive, not rejection rules"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    print(json.dumps(audit(p.parse_args().session),indent=2,allow_nan=False))
