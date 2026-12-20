"""Descriptive repeatability diagnostic for explicit development replay reports.

No independent validation, candidate promotion, operations or learning.
The block diagnostic excludes all same-minute collisions within a detector.
"""
import argparse
import hashlib
import json
from pathlib import Path
from auditar_robustez_familias_intravela import summary, blocks_by_unique_minute

MIN_BINARY=20
MIN_SESSIONS=2
MIN_BLOCKS=3
MIN_MATCHES_PER_BLOCK=12

def diagnose(sessions):
    """Each tuple is (session id, eligible window count, detector signals)."""
    details={}
    reasons=[]
    complete=[]
    active=0
    for session,eligible,signals in sessions:
        stats=summary(signals)
        blocks=blocks_by_unique_minute(signals)
        details[session]=dict(evaluated=eligible,all_outcomes=stats,unique_minute_diagnostic=blocks)
        if not eligible:
            if signals:
                raise ValueError("SIGNALS_WITHOUT_ELIGIBLE_WINDOWS")
            continue
        active+=1
        if stats["binary_count"]<MIN_BINARY:
            reasons.append("INSUFFICIENT_BINARY:"+session)
        elif stats["DIRECTIONAL_MATCH"]*5<stats["binary_count"]*3:
            reasons.append("SESSION_BELOW_60_PERCENT:"+session)
        for b in blocks["blocks"]:
            if b["complete"]:
                complete.append(b)
                if b["DIRECTIONAL_MATCH"]<MIN_MATCHES_PER_BLOCK:
                    reasons.append("BLOCK_BELOW_12_MATCHES:"+session+":"+str(b["index"]))
    if active<MIN_SESSIONS:
        reasons.append("INSUFFICIENT_ELIGIBLE_SESSIONS")
    if len(complete)<MIN_BLOCKS:
        reasons.append("INSUFFICIENT_COMPLETE_BLOCKS")
    return dict(status="DESCRIPTIVE_CRITERIA_MET" if not reasons else "NOT_MET",
                reasons=reasons,eligible_sessions=active,complete_blocks=len(complete),
                blocks_with_12_matches=sum(b["DIRECTIONAL_MATCH"]>=MIN_MATCHES_PER_BLOCK for b in complete),
                by_session=details)

def audit(reports):
    if not reports: raise ValueError("NO_REPORTS")
    seen=set();hashes=set();end=None
    for r in sorted(reports,key=lambda r:r["market_event_span_ns"][0]):
        if (r["status"]!="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY" or
            r["authorizes_trades"] is not False or r["authorizes_learning"] is not False or
            r["evaluation_sealed"] is not True):
            raise ValueError("UNSAFE_REPORT")
        if r["session"] in seen or r["manifest_sha256"] in hashes:
            raise ValueError("DUPLICATE_SESSION")
        seen.add(r["session"]);hashes.add(r["manifest_sha256"])
        start,last=r["market_event_span_ns"]
        if start>last or (end is not None and start//60_000_000_000<=end//60_000_000_000):
            raise ValueError("OVERLAPPING_SESSION")
        end=last
    windows={}
    for size in reports[0]["windows"]:
        names=set(reports[0]["windows"][size]["detectors"])
        if any(set(r["windows"][size]["detectors"])!=names for r in reports):
            raise ValueError("MIXED_DETECTOR_UNIVERSE")
        detectors={}
        for name in sorted(names):
            sessions=[]
            for r in reports:
                w=r["windows"][size]
                ss=[dict(s,session=r["session"]) for s in w["signals"] if s["detector"]==name]
                keys=[(s["asset"],s["minute"],s["direction"]) for s in ss]
                if len(keys)!=len(set(keys)):
                    raise ValueError("DUPLICATE_SIGNAL")
                for budget,expected in w["detectors"][name].items():
                    actual=summary(ss,budget)
                    if any(actual[k]!=expected[k] for k in ("candidates","DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")):
                        raise ValueError("SIGNAL_TOTAL_MISMATCH")
                sessions.append((r["session"],w["coverage"].get("evaluated",0),ss))
            detectors[name]=diagnose(sessions)
        windows[size]=detectors
    return dict(status="DEVELOPMENT_REPEATABILITY_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,
                criteria=dict(min_binary_per_eligible_session=MIN_BINARY,min_session_binary_match_fraction=.6,
                              min_eligible_sessions=MIN_SESSIONS,min_complete_blocks=MIN_BLOCKS,
                              min_matches_per_20_candidates=MIN_MATCHES_PER_BLOCK,block_resets_per_session=True),
                windows=windows,limitations=["Exploratory design criterion, not frozen independent validation",
                    "Session blocks reset; all same-minute collisions excluded only from block diagnostic",
                    "Flats and unverified count as nonmatches in block gate; all retained in summaries",
                    "No promotion even if descriptive criteria met; correlated historical outcomes"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports",type=Path,nargs="+")
    a=p.parse_args()
    raws=[x.read_bytes() for x in a.reports]
    r=audit([json.loads(x) for x in raws])
    r["derived_report_sha256"]=[hashlib.sha256(x).hexdigest() for x in raws]
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
