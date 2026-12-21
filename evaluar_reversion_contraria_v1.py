"""Frozen exploratory candidate: REVERSAL plus opposing 30-second net quote move.

Source reports are development-only. Re-run compare/pressure against verified
manifests for any new capture. This tool reports diagnostics and explicit
sample shortfalls, never independent acceptance, orders or learning.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from auditar_estabilidad_contextual import sealed,valid_row
from auditar_robustez_familias_intravela import summary,blocks_by_unique_minute
from auditar_presion_intravela import STATES
from comparar_familias_intravela_desarrollo import utc_day

CANDIDATE="REVERSAL_OPPOSED_30S_V1"
MIN_BINARY_PER_SESSION=20
MIN_BLOCKS=3
MIN_MATCHES_PER_BLOCK=12
MIN_INDEPENDENT_OUTCOMES=200
MIN_INDEPENDENT_UTC_DAYS=20
MIN_ACTIVE_UTC_DAYS=10


def candidate(row):
    # Neither label nor future target price participates in selection.
    return ("REVERSAL" in row["groups"] and
            row["features"]["windows"]["30"]["movement"]=="OPPOSED")


def unique_minutes(rows):
    groups=defaultdict(list)
    for r in rows:groups[r["minute"]].append(r)
    singles=[v[0] for _,v in sorted(groups.items()) if len(v)==1]
    excluded=[r for v in groups.values() if len(v)>1 for r in v]
    return singles,excluded


def diagnose(rows):
    # Preserve all candidates; de-overlap on preregistered reversal baseline,
    # NOT candidate outcomes or candidate-only collisions. Match both universes.
    reversal=[r for r in rows if "REVERSAL" in r["groups"]]
    selected=[r for r in reversal if candidate(r)]
    basis,collisions=unique_minutes(reversal)
    accepted=[r for r in basis if candidate(r)]
    excluded_selected=[r for r in collisions if candidate(r)]
    blocked=summary(excluded_selected)
    features={s:summary([r for r in reversal if r["features"]["windows"]["30"]["movement"]==s]) for s in STATES}
    return dict(baseline_all=summary(reversal),candidate_all=summary(selected),
                baseline_unique=summary(basis),candidate_unique=summary(accepted),
                excluded_baseline_collisions=summary(collisions),excluded_candidate_collisions=blocked,
                feature_partitions=features,blocks=blocks_by_unique_minute(accepted),
                coverage_fraction=len(accepted)/len(basis) if basis else None),accepted,basis


def audit(reports):
    if not reports:raise ValueError("NO_REPORTS")
    sessions={};hashes=set();all_keys=set();timeline=defaultdict(set);all_selected=[];all_basis=[]
    reasons=[];complete=[]
    for r in reports:
        sealed(r,"DEVELOPMENT_PRE_ENTRY_QUOTE_DIAGNOSTIC_ONLY")
        session=r["session"]
        if not isinstance(session,str) or not session or session in sessions or r["manifest_sha256"] in hashes:raise ValueError("DUPLICATE_SESSION")
        hashes.add(r["manifest_sha256"])
        rows=r["signals"]
        for s in rows:
            if s["session"]!=session:raise ValueError("SESSION_MISMATCH")
            valid_row(s,s["asset"],s["minute"],s["minute"])
            if s["features"]["windows"]["30"]["movement"] not in STATES:
                raise ValueError("INVALID_FEATURE_STATE")
            if not s["groups"] or len(set(s["groups"]))!=len(s["groups"]) or not set(s["groups"])<= {"REVERSAL","COMPRESSION","PULLBACK"}:
                raise ValueError("INVALID_GROUPS")
            if s["labels"]["100"] not in ("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED"):
                raise ValueError("INVALID_LABEL")
            key=(s["asset"],s["minute"])
            if key in all_keys:raise ValueError("DUPLICATE_OR_OVERLAPPING_WINDOW")
            all_keys.add(key)
            timeline[s["minute"]].add(session)
        actual=summary(rows)
        if any(actual[k]!=r["outcomes"][k] for k in ("candidates","DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")):
            raise ValueError("REPORT_TOTAL_MISMATCH")
        info,selected,basis=diagnose(rows)
        sessions[session]=info
        all_selected.extend(selected);all_basis.extend(basis)
        stats=info["candidate_unique"]
        if stats["binary_count"]<MIN_BINARY_PER_SESSION:reasons.append("INSUFFICIENT_SESSION_BINARY:"+session)
        elif stats["DIRECTIONAL_MATCH"]*5<stats["binary_count"]*3:reasons.append("SESSION_BELOW_60_PERCENT:"+session)
        for b in info["blocks"]["blocks"]:
            if b["complete"]:
                complete.append(b)
                if b["DIRECTIONAL_MATCH"]<MIN_MATCHES_PER_BLOCK:reasons.append("BLOCK_BELOW_12:"+session+":"+str(b["index"]))
    # Reject any cross-session overlap even if a different asset triggered.
    if any(len(v)>1 for v in timeline.values()):raise ValueError("OVERLAPPING_SESSION_MINUTES")
    if len(complete)<MIN_BLOCKS:reasons.append("INSUFFICIENT_COMPLETE_BLOCKS")
    if sum(v["baseline_all"]["candidates"]>0 for v in sessions.values())<2:reasons.append("INSUFFICIENT_SESSIONS")
    days={utc_day(s["minute"]) for s in all_selected}
    return dict(status="DEVELOPMENT_FROZEN_CANDIDATE_ONLY",candidate=CANDIDATE,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                rule="Reversal union, no directional conflicts, opposing closed 30s net quote move before entry receipt",
                baseline_unique=summary(all_basis),candidate_unique=summary(all_selected),
                coverage_fraction=len(all_selected)/len(all_basis) if all_basis else None,
                by_session=sessions,complete_blocks=len(complete),
                complete_blocks_at_least_12=sum(b["DIRECTIONAL_MATCH"]>=MIN_MATCHES_PER_BLOCK for b in complete),
                descriptive_repeatability="NOT_MET" if reasons else "DESCRIPTIVE_CRITERIA_MET",
                reasons=reasons,independent_evaluation="NOT_PERFORMED",
                prospective_minimums=dict(nonoverlapping_outcomes=MIN_INDEPENDENT_OUTCOMES,
                    utc_days=MIN_INDEPENDENT_UTC_DAYS,active_utc_days=MIN_ACTIVE_UTC_DAYS),
                development_active_days=len(days),
                limitations=["Exploratory hypothesis selected using these same sessions",
                             "Independent acceptance needs separate frozen horizon and audited source inventory",
                             "All baselines and candidates use observed directional labels, not broker outcomes"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports",type=Path,nargs="+")
    a=p.parse_args()
    raws=[p.read_bytes() for p in a.reports]
    r=audit([json.loads(x) for x in raws])
    r["derived_report_sha256"]=[hashlib.sha256(x).hexdigest() for x in raws]
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":main()
