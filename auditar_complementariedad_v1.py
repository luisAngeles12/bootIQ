"""Descriptive union of two previously explored hypotheses; never approves trading.

Inputs are DERIVED development reports from complete captures, not independent
evidence. Preserve each candidate's own overlap veto, then veto collisions
and opposing directions across candidates. No thresholds optimized.
"""
import argparse
import hashlib
import json
from collections import defaultdict,Counter
from pathlib import Path

from auditar_estabilidad_contextual import sealed
from evaluar_reversion_contraria_v1 import audit as audit_reversal,diagnose,unique_minutes
from auditar_aproximacion_nivel_v1 import NAMES
from auditar_robustez_familias_intravela import blocks_by_unique_minute,summary
from cribar_compresion_m1 import ASSETS

LABELS={"DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED"}
REV="REVERSAL_OPPOSED_30S_V1"
ACC=NAMES[0]


def stats(rows,denom):
    b=blocks_by_unique_minute(rows)
    if b["collision_candidates"]:raise ValueError("UNRESOLVED_COLLISIONS")
    s=summary(rows);wins=s["DIRECTIONAL_MATCH"];n=s["candidates"]
    complete=[x for x in b["blocks"] if x["complete"]]
    return dict(outcomes=s,coverage=n/denom if denom else None,
                conservative_fraction=wins/n if n else None,
                hypothetical_unit_pnl={str(p):round(p*wins-(n-wins),8) for p in (.75,.83)},
                complete_blocks=len(complete),blocks_at_least_12=sum(x["DIRECTIONAL_MATCH"]>=12 for x in complete),
                blocks=b["blocks"])


def combine(reversal,approach):
    by_minute=defaultdict(list)
    for name,rows in ((REV,reversal),(ACC,approach)):
        if len({r["minute"] for r in rows})!=len(rows):
            raise ValueError("SOURCE_COLLISIONS_NOT_RESOLVED")
        for r in rows:by_minute[r["minute"]].append((name,r))
    out=[];excluded=Counter();shared=Counter()
    for minute,v in sorted(by_minute.items()):
        names=sorted(name for name,_ in v)
        rows=[r for _,r in v]
        if len({r["session"] for r in rows})!=1:raise ValueError("OVERLAPPING_SESSIONS")
        if len(v)>1:
            shared["simultaneous_minutes"]+=1
            if len({r["asset"] for r in rows})!=1:
                excluded["different_asset_minutes"]+=1
                continue
            if len({r["direction"] for r in rows})!=1:
                excluded["opposed_direction_minutes"]+=1
                continue
            if len({r["labels"]["100"] for r in rows})!=1:
                raise ValueError("INCONSISTENT_SHARED_LABEL")
            shared["same_direction_deduplicated_minutes"]+=1
        out.append(dict(rows[0],hypotheses=names))
    return out,dict(excluded),dict(shared)


def _nonnegative_int(n):
    return type(n) is int and n>=0


def _approach_rows(report,session,start,end):
    rows=report["signals"];seen=set()
    for r in rows:
        if (r["session"]!=session or r["asset"] not in ASSETS or
            r["direction"] not in ("call","put") or r["detector"] not in NAMES or
            type(r["minute"]) is not int or r["minute"]%60 or not start<=r["minute"]<=end or
            set(r["labels"])!={"100"} or r["labels"]["100"] not in LABELS):
            raise ValueError("INVALID_APPROACH_SIGNAL")
        key=(r["asset"],r["minute"])
        if key in seen:raise ValueError("DUPLICATE_APPROACH_WINDOW")
        seen.add(key)
    if len(rows)>report["evaluated"]:raise ValueError("APPROACH_COUNT_EXCEEDS_COVERAGE")
    if set(report["results"])!=set(NAMES):raise ValueError("UNEXPECTED_APPROACH_DETECTORS")
    for name in NAMES:
        selected=[r for r in rows if r["detector"]==name]
        unique,_=unique_minutes(selected)
        for k,expected in (("outcomes",summary(selected)),("unique_minute",summary(unique))):
            actual=report["results"][name][k]
            if any(actual[x]!=expected[x] for x in ("candidates",*LABELS)):
                raise ValueError("APPROACH_TOTAL_MISMATCH")
    return unique_minutes([r for r in rows if r["detector"]==ACC])[0]


def analyze(triples):
    if not triples:raise ValueError("NO_SESSIONS")
    audit_reversal([p for _,p,_ in triples])
    by_session={};all_rows=[];all_rev=[];all_acc=[];spans=[];denom=0;hashes=set()
    for base,p,a in triples:
        sealed(base,"DEVELOPMENT_DIRECTIONAL_STUDY_ONLY")
        sealed(p,"DEVELOPMENT_PRE_ENTRY_QUOTE_DIAGNOSTIC_ONLY")
        sealed(a,"DEVELOPMENT_RECEIPT_PREFIX_ONLY")
        session=base["session"];h=base["manifest_sha256"]
        if any(x["session"]!=session or x["manifest_sha256"]!=h for x in (p,a)):
            raise ValueError("SOURCE_IDENTITY_MISMATCH")
        if session in by_session or h in hashes:raise ValueError("DUPLICATE_SESSION")
        hashes.add(h)
        first,last=base["market_event_span_ns"]
        if not all(_nonnegative_int(x) for x in (first,last)) or first>last:raise ValueError("INVALID_SPAN")
        start=first//60_000_000_000*60;end=last//60_000_000_000*60
        spans.append((start,end))
        n=base["windows"]["24"]["coverage"]["evaluated"]
        m=a["evaluated"]
        if not _nonnegative_int(n) or not _nonnegative_int(m) or m>n:
            raise ValueError("INVALID_COVERAGE")
        if any(not start<=r["minute"]<=end for r in p["signals"]):raise ValueError("PRESSURE_OUTSIDE_SPAN")
        if len(p["signals"])>n:raise ValueError("PRESSURE_COUNT_EXCEEDS_COVERAGE")
        _,rev,_=diagnose(p["signals"])
        acc=_approach_rows(a,session,start,end)
        union,excluded,shared=combine(rev,acc)
        by_session[session]=dict(manifest_sha256=h,all_windows=n,receipt_windows=m,
                                 reversal=stats(rev,n),acceleration=stats(acc,m),
                                 union=stats(union,n),excluded=excluded,shared=shared)
        all_rows.extend(union);all_rev.extend(rev);all_acc.extend(acc);denom+=n
    spans.sort()
    if any(b[0]<=a[1] for a,b in zip(spans,spans[1:])):raise ValueError("OVERLAPPING_SESSION_SPANS")
    # The sum is an upper bound before cross-candidate deduplication.
    return dict(status="DEVELOPMENT_COMPLEMENTARITY_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,independent=False,
                common_denominator=denom,maximum_union_coverage=(len(all_rev)+len(all_acc))/denom if denom else None,
                reversal=stats(all_rev,denom),acceleration_common_denominator=stats(all_acc,denom),
                union=stats(all_rows,denom),by_session=by_session,
                limitations=["Both candidates were discovered on these sessions; selection is retrospective.",
                             "Common denominator is the full evaluated 24-bar normalization universe; acceleration uses stricter receipt readiness.",
                             "Labels are observed directional outcomes, not execution or broker payout.",
                             "Flat and unverified are counted as losses in hypothetical unit PnL. No operational authorization."])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pair",nargs=3,type=Path,action="append",required=True,metavar=("BASE","PRESSURE","APPROACH"))
    args=p.parse_args();triples=[];digests=[]
    for paths in args.pair:
        raw=[x.read_bytes() for x in paths]
        hashes=[hashlib.sha256(x).hexdigest() for x in raw]
        t=[json.loads(x) for x in raw]
        if t[1]["derived_report_sha256"]!=hashes[0]:raise ValueError("PRESSURE_BASE_HASH_MISMATCH")
        triples.append(t);digests.append(hashes)
    r=analyze(triples);r["report_sha256"]=digests
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":main()
