"""Matched descriptive confirmation diagnostics, no new filter or strategy.

Join previously verified raw-derived reports by exact asset/minute/sequence.
Compare pre-existing geometric refinements and all pressure states, not winners.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from auditar_falsa_ruptura_recepcion_v1 import NAME,unique_minutes
from auditar_presion_intravela import STATES,WINDOWS
from auditar_robustez_familias_intravela import summary
from auditar_estabilidad_contextual import sealed
from auditar_confluencia_contextual import classify,GROUP_BY_NAME,EXCLUDED

REFINEMENTS=("GEO_FALSA_RUPTURA_TESTADA","GEO_FALSA_RUPTURA_CONFIRMACION")


def key(r):
    return (r["asset"],r["minute"],r["direction"],r["entry_sequence"])


def index(rows):
    result={}
    for r in rows:
        k=key(r)
        if k in result:raise ValueError("DUPLICATE_WINDOW")
        result[k]=r
    return result


def require_identity(a,b):
    if key(a)!=key(b) or a["regime"]!=b["regime"] or a["labels"]["100"]!=b["labels"]["100"]:
        raise ValueError("SIGNAL_MISMATCH")


def check_features(s):
    f=s["features"]
    for n in WINDOWS:
        for metric in ("movement","pressure"):
            if f["windows"][str(n)][metric] not in STATES:raise ValueError("INVALID_STATE")
    if f["opening_quote_gap"] not in STATES:raise ValueError("INVALID_STATE")


def join(base,pressure,receipt,base_raw):
    sealed(base,"DEVELOPMENT_DIRECTIONAL_STUDY_ONLY")
    sealed(pressure,"DEVELOPMENT_PRE_ENTRY_QUOTE_DIAGNOSTIC_ONLY")
    sealed(receipt,"DEVELOPMENT_RECEIPT_LATENCY_ONLY")
    if (not base["session"]==pressure["session"]==receipt["session"] or
            not base["manifest_sha256"]==pressure["manifest_sha256"]==receipt["manifest_sha256"] or
            pressure["derived_report_sha256"]!=hashlib.sha256(base_raw).hexdigest() or
            receipt["baseline_equivalent"] is not True or receipt["confirmatory_evidence"] is not False):
        raise ValueError("REPORT_SOURCE_MISMATCH")
    signals=base["windows"]["24"]["signals"]
    parent=index([s for s in signals if s["detector"]==NAME])
    r_index=index(receipt["signals"])
    if set(parent)!=set(r_index):raise ValueError("PARENT_UNIVERSE_MISMATCH")
    for k in parent:require_identity(parent[k],r_index[k])
    children={n:index([s for s in signals if s["detector"]==n]) for n in REFINEMENTS}
    for rows in children.values():
        if not set(rows)<=set(parent):raise ValueError("REFINEMENT_OUTSIDE_PARENT")
        for k,r in rows.items():require_identity(parent[k],r)
    p_index=index(pressure["signals"])
    # The pressure report must cover the whole pre-existing confluence universe.
    families={n:[dict(s,session=base["session"]) for s in signals if s["detector"]==n]
              for n in (*GROUP_BY_NAME,*EXCLUDED)}
    cohorts,_,*_=classify(families)
    expected={(s["asset"],s["minute"],s["direction"]):s for s in cohorts["UNANIMOUS_UNION"]}
    actual={(s["asset"],s["minute"],s["direction"]):s for s in pressure["signals"]}
    if len(actual)!=len(p_index) or set(expected)!=set(actual):raise ValueError("PRESSURE_UNIVERSE_MISMATCH")
    seqs=defaultdict(set)
    for n in GROUP_BY_NAME:
        for s in families[n]:seqs[s["asset"],s["minute"]].add(s["entry_sequence"])
    for k,s in actual.items():
        e=expected[k]
        if s["session"]!=base["session"] or seqs[s["asset"],s["minute"]]!={s["entry_sequence"]}:
            raise ValueError("PRESSURE_ENTRY_MISMATCH")
        check_features(s)
        if e["labels"]!=s["labels"] or e["regime"]!=s["regime"] or e["groups"]!=s["groups"]:
            raise ValueError("PRESSURE_UNIVERSE_MISMATCH")
    selected=unique_minutes(receipt["signals"])
    result=[]
    for s in selected:
        if s["receipt_status"]!="CONTEXT_IDENTICAL":continue
        k=key(s)
        if k not in p_index:raise ValueError("MISSING_PRESSURE_ROW")
        p=p_index[k];require_identity(s,p)
        if p.get("session")!=receipt["session"] or "REVERSAL" not in p["groups"]:raise ValueError("PRESSURE_GROUP_MISMATCH")
        f=p["features"]
        result.append(dict(s,session=receipt["session"],features=f,
                           retained={n:k in children[n] for n in REFINEMENTS}))
    return result


def counts(rows):
    x=summary(rows);n=x["candidates"];w=x["DIRECTIONAL_MATCH"]
    return dict(candidates=n,matches=w,fraction=w/n if n else None,
                mismatches=x["DIRECTIONAL_MISMATCH"],flat=x["FLAT"],unverified=x["UNVERIFIED"])


def partitions(rows,*,refinements=True):
    r={}
    for n in REFINEMENTS if refinements else ():
        r[n]={str(state):counts([s for s in rows if s["retained"][n]==state]) for state in (True,False)}
    for n in WINDOWS:
        for k in ("movement","pressure"):
            r[f"{n}_{k}"]={state:counts([s for s in rows if s["features"]["windows"][str(n)][k]==state])
                          for state in STATES}
    r["opening_quote_gap"]={state:counts([s for s in rows if s["features"]["opening_quote_gap"]==state])
                           for state in STATES}
    return r


def union_partitions(rows):
    # Collision veto on full confluence universe, then membership; groups overlap.
    return {g:dict(total=counts(sub),partitions=partitions(sub,refinements=False))
            for g in ("ALL","REVERSAL","COMPRESSION","PULLBACK")
            for sub in [[s for s in rows if g=="ALL" or g in s["groups"]]]}


def audit(triples):
    if len(triples)!=3:raise ValueError("THREE_SESSIONS_REQUIRED")
    seen=set();manifests=set();end=None
    rows=[];sessions={};union=[];union_sessions={}
    for b,p,r,raw in sorted(triples,key=lambda x:x[0]["market_event_span_ns"][0]):
        session=b["session"];sha=b["manifest_sha256"];start,last=b["market_event_span_ns"]
        if session in seen or sha in manifests or start>last or end is not None and start//60_000_000_000<=end//60_000_000_000:
            raise ValueError("DUPLICATE_OR_OVERLAPPING_SESSION")
        seen.add(session);manifests.add(sha);end=last
        local=join(b,p,r,raw);rows.extend(local)
        unique=unique_minutes(p["signals"]);union.extend(unique)
        union_sessions[session]=union_partitions(unique)
        sessions[session]={regime:dict(total=counts(sub),partitions=partitions(sub))
                           for regime in ("MIXTO","RANGO") for sub in [[s for s in local if s["regime"]==regime]]}
    pooled={regime:dict(total=counts(sub),partitions=partitions(sub))
            for regime in ("MIXTO","RANGO") for sub in [[s for s in rows if s["regime"]==regime]]}
    return dict(status="DEVELOPMENT_CONFIRMATION_DIAGNOSTIC_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,confirmatory_evidence=False,
                policy="Parent global-minute veto then receipt gate; compare all existing states; no promotion",
                by_session=sessions,pooled=pooled,union_by_session=union_sessions,union_pooled=union_partitions(union))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--triple",action="append",nargs=3,type=Path,required=True,metavar=("BASE","PRESSURE","RECEIPT"))
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    triples=[]
    for base,pressure,receipt in a.triple:
        raw=base.read_bytes();triples.append((json.loads(raw),json.loads(pressure.read_bytes()),json.loads(receipt.read_bytes()),raw))
    result=audit(triples)
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result["pooled"],indent=2))
if __name__=="__main__":main()
