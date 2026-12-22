"""Development comparison of collision veto and earliest observed candidate.

One candidate per UTC minute. Do not choose based on outcome or change bot.
All 24-M1 and 181-M1 universes fixed; no parameter fitting or promotion.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from auditar_estabilidad_tres_sesiones_v1 import audit as verify24, FAMILIES, BUDGETS, measure
from auditar_confluencia_contextual import GROUP_BY_NAME, oriented
from comparar_familias_intravela_desarrollo import FAMILIES as ORIGINAL, LABELS
from auditar_robustez_familias_intravela import summary

LONG=ORIGINAL[181]
SHORT_SETUP=tuple(n for n in FAMILIES if n!="IMP_REFERENCIA")


def check_long(r):
    w=r["windows"]["181"]
    eligible=w["coverage"]["evaluated"]
    if type(eligible) is not int or eligible<=0 or set(w["detectors"])!=set(LONG):
        raise ValueError("INVALID_LONG_UNIVERSE")
    groups={n:[] for n in LONG}
    seen=set()
    lo,hi=r["market_event_span_ns"]
    for s in w["signals"]:
        key=(s["detector"],s["asset"],s["minute"],s["direction"])
        if (s["detector"] not in groups or not isinstance(s["asset"],str) or not s["asset"] or
            type(s["entry_sequence"]) is not int or s["entry_sequence"]<=0 or
            type(s["minute"]) is not int or s["minute"]%60 or
            not lo//60_000_000_000<=s["minute"]//60<=hi//60_000_000_000 or
            s["direction"] not in ("call","put") or set(s["labels"])!=set(BUDGETS) or
            any(x not in LABELS for x in s["labels"].values()) or key in seen):
            raise ValueError("INVALID_LONG_SIGNAL")
        seen.add(key);groups[s["detector"]].append(s)
    for n,rows in groups.items():
        if len({(s["asset"],s["minute"]) for s in rows})>eligible:raise ValueError("INVALID_LONG_COVERAGE")
        for b in BUDGETS:
            observed=summary(rows,b)
            if any(w["detectors"][n][b][k]!=observed[k] for k in ("candidates",*LABELS)):
                raise ValueError("LONG_TOTAL_MISMATCH")


def dedup(rows):
    by_window=defaultdict(list)
    for s in rows:
        if type(s["entry_sequence"]) is not int or s["entry_sequence"]<=0:
            raise ValueError("INVALID_ENTRY_SEQUENCE")
        by_window[s["asset"],s["minute"]].append(s)
    result=[];opposed=0
    for key,items in by_window.items():
        first=items[0];labels=oriented(first)
        if any(s["entry_sequence"]!=first["entry_sequence"] or s["session"]!=first["session"] or
               s["regime"]!=first["regime"] or oriented(s)!=labels for s in items):
            raise ValueError("INCONSISTENT_WINDOW")
        if len({s["direction"] for s in items})!=1:
            opposed+=1;continue
        result.append(first)
    return result,opposed


def arbitrate(rows):
    by_minute=defaultdict(list); seen=set()
    for s in rows:
        seq=s["entry_sequence"]
        if seq in seen:raise ValueError("DUPLICATE_ENTRY_SEQUENCE")
        seen.add(seq);by_minute[s["minute"]].append(s)
    strict=[];first=[];recovered=[]
    for minute,items in sorted(by_minute.items()):
        chosen=min(items,key=lambda s:s["entry_sequence"])
        first.append(chosen)
        if len(items)==1:strict.append(chosen)
        else:recovered.append(chosen)
    return strict,first,recovered


def compare_scope(rows,eligible,*,mixed=False):
    unique,opposed=dedup(rows)
    strict,first,recovered=arbitrate(unique)
    if mixed:
        # Inherits the prior false-breakout diagnostic: choose/veto before checking regime.
        strict,first,recovered=([r for r in x if r["regime"]=="MIXTO"] for x in (strict,first,recovered))
    return dict(raw_votes=len(rows),unambiguous_asset_minutes=len(unique),opposed_asset_minutes=opposed,
                strict_veto=measure(strict,eligible),earliest_sequence=measure(first,eligible),
                recovered_collision_only=summary(recovered))


def audit(reports):
    verify24(reports)
    out={};sources=[]
    for r in sorted(reports,key=lambda r:r["market_event_span_ns"][0]):
        check_long(r);session=r["session"]
        short=r["windows"]["24"];long=r["windows"]["181"]
        s=[dict(x,session=session) for x in short["signals"]]
        l=[dict(x,session=session) for x in long["signals"]]
        setup=[x for x in s if x["detector"] in SHORT_SETUP]
        n=short["coverage"]["evaluated"];m=long["coverage"]["evaluated"]
        sources.append(dict(session=session,manifest_sha256=r["manifest_sha256"],short_eligible=n,long_eligible=m))
        scopes={
            "MECHANISM_UNION_24":([x for x in s if x["detector"] in GROUP_BY_NAME],n,False),
            "ALL_SETUP_24":(setup,n,False),
            "FALSE_BREAKOUT_MIXTO":([x for x in s if x["detector"]=="GEO_FALSA_RUPTURA_2"],n,True),
            "LONG_181":(l,m,False),
            "COMBINED_24_181":(setup+l,n,False),
        }
        for name,(rows,eligible,mixed) in scopes.items():
            out.setdefault(name,{})[session]=compare_scope(rows,eligible,mixed=mixed)
    return dict(status="DEVELOPMENT_COVERAGE_ONLY",authorizes_trades=False,authorizes_learning=False,
                evaluation_sealed=True,confirmatory_evidence=False,sources=sources,scopes=out,
                policy="Window disagreement veto; compare global minute veto vs lowest entry sequence; normalization+100ms proxy; no strict receipt claim")


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("reports",type=Path,nargs=3)
    p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    raw=[x.read_bytes() for x in a.reports];r=audit([json.loads(x) for x in raw])
    r["report_sha256"]=[hashlib.sha256(x).hexdigest() for x in raw]
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    for name,v in r["scopes"].items():
        print(name)
        for session,x in v.items():
            print(session,[(k,x[k]["unique"]["DIRECTIONAL_MATCH"],x[k]["unique"]["candidates"],round(x[k]["coverage"]*100,2)) for k in ("strict_veto","earliest_sequence")])
if __name__=="__main__":main()
