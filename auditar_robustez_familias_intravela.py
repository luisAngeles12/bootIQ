"""Descriptive cross-session robustness of existing replay signals.

No selection, training, broker outcomes or change to operational strategies.
CLI replays explicitly admitted development captures before aggregation.
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from comparar_familias_intravela_desarrollo import FAMILIES, LABELS, REPLAY_BUDGETS_MS, compare_batch

BUDGET="100"
BLOCK=20

def summary(signals, budget=BUDGET):
    c=Counter(s["labels"][budget] for s in signals)
    win,loss=c["DIRECTIONAL_MATCH"],c["DIRECTIONAL_MISMATCH"]
    n=win+loss
    rate=win/n if n else None
    if n:
        z=1.959963984540054
        denom=1+z*z/n
        center=(rate+z*z/(2*n))/denom
        half=z*math.sqrt(rate*(1-rate)/n+z*z/(4*n*n))/denom
        interval=[max(0.0,center-half),min(1.0,center+half)]
    else:
        interval=None
    return dict(candidates=len(signals),**{k:c[k] for k in LABELS},
                binary_count=n,match_fraction=rate,wilson_95_descriptive=interval)

def grouped(signals, key):
    groups=defaultdict(list)
    for s in signals:
        groups[s[key]].append(s)
    return {k:summary(v) for k,v in sorted(groups.items())}

def blocks_by_unique_minute(signals):
    # Exclude all simultaneous candidates, never choose the winner of a collision.
    groups=defaultdict(list)
    for s in signals:
        groups[s["minute"]].append(s)
    collisions={m:v for m,v in groups.items() if len(v)>1}
    single=[v[0] for m,v in sorted(groups.items()) if len(v)==1]
    blocks=[]
    for i in range(0,len(single),BLOCK):
        rows=single[i:i+BLOCK]
        blocks.append(dict(index=i//BLOCK+1,complete=len(rows)==BLOCK,
                           first_minute=rows[0]["minute"],last_minute=rows[-1]["minute"],
                           sessions=sorted({s["session"] for s in rows}),**summary(rows)))
    return dict(total_minutes=len(groups),collision_minutes=len(collisions),
                collision_candidates=sum(map(len,collisions.values())),
                collision_outcomes=summary([s for v in collisions.values() for s in v]),
                unique_minute_outcomes=summary(single),blocks=blocks,
                complete_blocks=sum(b["complete"] for b in blocks))

def aggregate(reports):
    """Pure report aggregation; callers must obtain reports from verified replay."""
    if not reports:
        raise ValueError("NO_REPORTS")
    seen_sessions=set()
    seen_hashes=set()
    end=None
    for r in sorted(reports,key=lambda r:r["market_event_span_ns"][0]):
        if (r["status"]!="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY"
            or r["authorizes_trades"] is not False or r["authorizes_learning"] is not False
            or r["evaluation_sealed"] is not True):
            raise ValueError("UNSAFE_REPORT")
        if r["session"] in seen_sessions or r["manifest_sha256"] in seen_hashes:
            raise ValueError("DUPLICATE_SESSION")
        seen_sessions.add(r["session"])
        seen_hashes.add(r["manifest_sha256"])
        start,last=r["market_event_span_ns"]
        if start>last or (end is not None and start//60_000_000_000<=end//60_000_000_000):
            raise ValueError("OVERLAPPING_OR_INVALID_EVENT_SPAN")
        end=last
    windows={}
    budgets={str(x) for x in REPLAY_BUDGETS_MS}
    for size,names in FAMILIES.items():
        result={}
        eligible=sum(r["windows"][str(size)]["coverage"].get("evaluated",0) for r in reports)
        by_detector={n:[] for n in names}
        seen=set()
        for r in reports:
            w=r["windows"][str(size)]
            local={n:[] for n in names}
            for s in w["signals"]:
                if (s["detector"] not in names or s["direction"] not in ("call","put")
                    or type(s["minute"]) is not int or s["minute"]%60
                    or not r["market_event_span_ns"][0]//60_000_000_000<=s["minute"]//60<=r["market_event_span_ns"][1]//60_000_000_000
                    or set(s["labels"])!=budgets or any(x not in LABELS for x in s["labels"].values())):
                    raise ValueError("INVALID_SIGNAL")
                key=(r["session"],s["detector"],s["asset"],s["minute"],s["direction"])
                if key in seen:
                    raise ValueError("DUPLICATE_SIGNAL")
                seen.add(key)
                row=dict(s,session=r["session"])
                local[s["detector"]].append(row)
                by_detector[s["detector"]].append(row)
            for n in names:
                for b in budgets:
                    actual=summary(local[n],b)
                    if any(w["detectors"][n][b][k]!=actual[k] for k in ("candidates",*LABELS)):
                        raise ValueError("SIGNAL_TOTAL_MISMATCH")
        for n,signals in by_detector.items():
            result[n]=dict(all_outcomes=summary(signals),
                candidates_per_evaluated_window=len(signals)/eligible if eligible else None,
                by_session={r["session"]:summary([s for s in signals if s["session"]==r["session"]]) for r in reports},
                by_asset=grouped(signals,"asset"),by_regime=grouped(signals,"regime"),
                by_direction=grouped(signals,"direction"),
                by_budget={b:summary(signals,b) for b in sorted(budgets,key=int)},
                budget_sensitive_candidates=sum(len(set(s["labels"].values()))>1 for s in signals),
                unique_minute_diagnostic=blocks_by_unique_minute(signals))
        windows[str(size)]=dict(evaluated=eligible,detectors=result)
    return dict(status="DEVELOPMENT_ROBUSTNESS_ONLY",authorizes_trades=False,
        authorizes_learning=False,evaluation_sealed=True,primary_budget_ms=int(BUDGET),
        block_size=BLOCK,sessions=[dict(session=r["session"],manifest_sha256=r["manifest_sha256"]) for r in reports],
        windows=windows,limitations=[
            "No outcome-based selection; all candidates retained in full summaries",
            "Unique-minute diagnostic excludes every simultaneous candidate within a detector and context; does not establish independence",
            "Blocks count candidates, including flat and unverified; trailing partial block reported",
            "Wilson intervals are descriptive, not valid independent confirmation for correlated outcomes",
            "All data consumed for development; directional labels are not broker results"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch-plan",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(aggregate(compare_batch(a.batch_plan)["sessions"]),indent=2,allow_nan=False))

if __name__=="__main__":
    main()
