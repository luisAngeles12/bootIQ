"""Receipt-time window diagnostics. No labels, freshness certification or trading."""
import argparse
import json
from collections import Counter
from pathlib import Path
from almacenar_intravela_v2 import verify,open_segment
from calidad_temporal_intravela_v2 import Quality,NS

WINDOWS=(5,10,15,30,60,120)

class Windows:
    def __init__(self):
        self.quality=Quality()
        self.streams={}
        self.last_global_fault=None

    def add(self,row):
        result=self.quality.add(row)
        t=row["monotonic_ns"]
        key=result["stream"]
        state=self.streams.setdefault(key,dict(first=t,last_flag=None))
        if any(reason in result["reasons"] for reason in ("GLOBAL_GAP","LOCAL_CLOCK_STEP")):
            self.last_global_fault=t
        if result["status"]=="FLAGGED":
            state["last_flag"]=t
        flags=[x for x in (state["last_flag"],self.last_global_fault) if x is not None]
        last_fault=max(flags) if flags else None
        windows={}
        for seconds in WINDOWS:
            start=t-seconds*NS
            if state["first"]>start:
                status="INSUFFICIENT_HISTORY"
            elif last_fault is not None and last_fault>=start:
                status="FLAGGED_CONTEXT"
            else:
                status="NO_DIAGNOSTIC_FLAG"
            windows[str(seconds)]=status
        return dict(sequence=result["sequence"],stream=key,windows=windows)

def audit(path):
    path=Path(path)
    m=verify(path)
    engine=Windows()
    totals={str(w):Counter() for w in WINDOWS}
    streams={}
    for s in m["segments"]:
        with open_segment(path/s["file"],"rt") as f:
            for line in f:
                r=engine.add(json.loads(line))
                counts=streams.setdefault(r["stream"],{str(w):Counter() for w in WINDOWS})
                for w,status in r["windows"].items():
                    counts[w][status]+=1
                    totals[w][status]+=1
    def report(c):
        n=sum(c.values())
        return dict(records=n,insufficient=c["INSUFFICIENT_HISTORY"],
                    flagged=c["FLAGGED_CONTEXT"],unflagged=c["NO_DIAGNOSTIC_FLAG"],
                    unflagged_fraction=c["NO_DIAGNOSTIC_FLAG"]/n if n else None)
    return dict(session=m["session"],records=m["records"],status="DEVELOPMENT_ONLY",
                windows={k:report(v) for k,v in totals.items()},
                streams={k:{w:report(c) for w,c in v.items()} for k,v in sorted(streams.items())},
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                limitations=["Closed receipt-time windows [t-W,t], evaluated at observed records only",
                             "Insufficient history takes precedence over flags",
                             "Global gap and local clock step invalidate every stream context",
                             "No flag is not proof of continuous ticks or absolute freshness",
                             "No labels or retrospective changes; experimental policy"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    print(json.dumps(audit(p.parse_args().session),indent=2,allow_nan=False))
