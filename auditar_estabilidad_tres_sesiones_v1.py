"""Fixed development screen across three verified 24-M1 replay reports.

No selection for deployment. The decision clock is normalization, not receipt.
Reports must be independently regenerated from sealed raw captures.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from auditar_robustez_familias_intravela import blocks_by_unique_minute, summary, LABELS
from auditar_confluencia_contextual import classify, GROUP_BY_NAME, EXCLUDED

FAMILIES = tuple(GROUP_BY_NAME) + tuple(EXCLUDED) + ("RUPTURA_RETEST", "CONTINUACION_TENDENCIA")
BUDGETS = ("0", "5", "20", "100")


def measure(rows, eligible):
    b = blocks_by_unique_minute(rows)
    s = b["unique_minute_outcomes"]
    n, wins = s["candidates"], s["DIRECTIONAL_MATCH"]
    blocks = [dict(x, conservative_fraction=x["DIRECTIONAL_MATCH"]/x["candidates"])
              for x in b["blocks"]]
    return dict(raw=summary(rows), unique=s, collision_minutes=b["collision_minutes"],
                collision_candidates=b["collision_candidates"], blocks=blocks,
                fraction=wins/n if n else None, coverage=n/eligible,
                pnl_075=(175*wins-100*n)/100, pnl_083=(183*wins-100*n)/100,
                meets_session_screen=(n>=20 and 5*wins>=3*n and 100*n>=5*eligible
                    and 175*wins>100*n and all(5*x["DIRECTIONAL_MATCH"]>=3*x["candidates"]
                                                for x in blocks if x["complete"])))


def audit(reports):
    if len(reports)!=3:
        raise ValueError("THREE_SESSIONS_REQUIRED")
    sessions, hashes, end = set(), set(), None
    all_results = {}
    sources = []
    for r in sorted(reports,key=lambda x:x["market_event_span_ns"][0]):
        if (r["status"]!="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY" or
                r["authorizes_trades"] is not False or r["authorizes_learning"] is not False or
                r["evaluation_sealed"] is not True):
            raise ValueError("UNSAFE_REPORT")
        session, digest = r["session"], r["manifest_sha256"]
        start, last = r["market_event_span_ns"]
        if session in sessions or digest in hashes or start>last or (
                end is not None and start//60_000_000_000<=end//60_000_000_000):
            raise ValueError("DUPLICATE_OR_OVERLAPPING_SESSION")
        sessions.add(session); hashes.add(digest); end=last
        w = r["windows"]["24"]
        eligible=w["coverage"]["evaluated"]
        if type(eligible) is not int or eligible<=0 or set(w["detectors"])!=set(FAMILIES):
            raise ValueError("INVALID_UNIVERSE")
        local={n:[] for n in FAMILIES}
        seen=set()
        for row in w["signals"]:
            n, asset, minute = row["detector"],row["asset"],row["minute"]
            key=(n,asset,minute)
            if (n not in local or not isinstance(asset,str) or not asset or
                row["direction"] not in ("call","put") or type(minute) is not int or minute%60 or
                not start//60_000_000_000<=minute//60<=last//60_000_000_000 or
                set(row["labels"])!=set(BUDGETS) or
                any(v not in LABELS for v in row["labels"].values()) or key in seen):
                raise ValueError("INVALID_OR_DUPLICATE_SIGNAL")
            seen.add(key)
            local[n].append(dict(row,session=session))
        for n,rows in local.items():
            if len(rows)>eligible:
                raise ValueError("INVALID_COVERAGE")
            for b in BUDGETS:
                s=summary(rows,b)
                if any(w["detectors"][n][b][k]!=s[k] for k in ("candidates",*LABELS)):
                    raise ValueError("SIGNAL_TOTAL_MISMATCH")
        cohorts, conflicts, *_ = classify({n:local[n] for n in (*GROUP_BY_NAME,*EXCLUDED)})
        sources.append(dict(session=session,manifest_sha256=digest,market_event_span_ns=[start,last],
                           coverage=w["coverage"],mechanism_conflict_windows=len(conflicts)))
        for n,rows in {**local,**cohorts}.items():
            all_results.setdefault(n,{})[session]=measure(rows,eligible)
    results={}
    for n, per_session in all_results.items():
        values=list(per_session.values())
        total=sum(x["unique"]["candidates"] for x in values)
        wins=sum(x["unique"]["DIRECTIONAL_MATCH"] for x in values)
        results[n]=dict(kind="DETECTOR" if n in FAMILIES else "MECHANISM_COHORT",
                        by_session=per_session,pooled_candidates=total,pooled_matches=wins,
                        pooled_fraction=wins/total if total else None,
                        meets_development_screen=all(x["meets_session_screen"] for x in values))
    return dict(status="DEVELOPMENT_SCREEN_ONLY",authorizes_trades=False,authorizes_learning=False,
                evaluation_sealed=True,confirmatory_evidence=False,
                clock="NORMALIZATION_PLUS_100MS_DIRECTIONAL_PROXY",
                policy=dict(session_candidates_min=20,session_fraction_min=.6,coverage_min=.05,
                            complete_block_size=20,block_fraction_min=.6,
                            payout_stress=[.75,.83],flat_unverified="NON_MATCH",
                            simultaneous_minutes="EXCLUDE_ALL",blocks="RESET_PER_SESSION"),
                sources=sources,results=results)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports",nargs=3,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    payloads=[p.read_bytes() for p in a.reports]
    result=audit([json.loads(b) for b in payloads])
    result["report_sha256"]=[hashlib.sha256(b).hexdigest() for b in payloads]
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
    print(result["status"])
    for name,row in result["results"].items():
        print(name, [(x["unique"]["DIRECTIONAL_MATCH"],x["unique"]["candidates"]) for x in row["by_session"].values()],
              row["meets_development_screen"])
if __name__=="__main__":
    main()
