"""Descriptive development-only pattern filter evaluation."""
import argparse
import json
from collections import defaultdict
from patrones_secuenciales_prospectivos import collect as collect_patterns, PATTERNS
from auditar_variables_prospectivas import collect as collect_features
from regimenes_prospectivos import assign, TREND, VOL
from auditar_selectores_prospectivos import select
from evaluar_patrones_secuenciales import stats
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from evaluar_validacion_independiente import day_utc

REGIMES=tuple(t+":"+v for t in TREND for v in VOL)


def reconcile(candles,*,start,end):
    candles=tuple(candles)
    p=collect_patterns(candles,start=start,end=end)
    f=collect_features(candles,start=start,end=end)
    key=lambda r:(r["asset"],r["signal_ts"])
    if list(map(key,p))!=list(map(key,f)):
        raise ValueError("COHORT_MISMATCH")
    g={key(r):r for r in assign(f)}
    rows=[]
    for a,b in zip(p,f):
        context=g.get(key(a))
        if context is None:
            continue
        change=b["features"]["return1"]
        rows.append(dict(a,outcome=b["outcome"],recent_direction=int(change>0)-int(change<0),
                         regime=context["trend"]+":"+context["volatility"]))
    return rows,len(p)


def compare(rows,pattern,denominator):
    present=[r for r in rows if pattern in r["patterns"]]
    absent=[r for r in rows if pattern not in r["patterns"]]
    def direction(r):
        return {1:"CALL",-1:"PUT",0:None}[r["recent_direction"]]
    mismatch=sum(r["patterns"][pattern]!=direction(r) for r in present)
    def evaluate(rs,inverse=False):
        pairs=[]
        for r in rs:
            d=direction(r)
            if inverse and d is not None:
                d="PUT" if d=="CALL" else "CALL"
            pairs.append((d,r["outcome"]))
        return stats(pairs,denominator)
    strata=defaultdict(lambda:[[],[]])
    for r in rows:
        if r["recent_direction"]:
            k=(r["asset"],day_utc(r["signal_ts"]),r["recent_direction"])
            strata[k][int(pattern not in r["patterns"])].append(r)
    reports={}
    for name,inverse in (("PERSISTENCE",False),("REVERSAL",True)):
        a,b=evaluate(present,inverse),evaluate(absent,inverse)
        weight=0
        control=0.
        observed=0.
        matched_strata=0
        for x,y in strata.values():
            sx,sy=evaluate(x,inverse),evaluate(y,inverse)
            if sx["n"] and sy["n"]:
                weight+=sx["n"]
                observed+=sx["wins"]
                control+=sx["n"]*sy["winrate"]
                matched_strata+=1
        reports[name]=dict(present=a,absent=b,matched_binary=weight,
            unmatched_present_binary=a["n"]-weight,matched_strata=matched_strata,
            standardized_present_wr=observed/weight if weight else None,
            standardized_control_wr=control/weight if weight else None,
            standardized_delta=(observed-control)/weight if weight else None,
            pnl83_per_universe=a["pnl83"]/denominator if denominator else None,
            pnl75_per_universe=a["pnl75"]/denominator if denominator else None)
    return dict(present=len(present),absent=len(absent),direction_mismatches=mismatch,models=reports)


def describe(rows):
    groups={g:[] for g in REGIMES}
    for r in rows:
        groups[r["regime"]].append(r)
    return dict(opportunities=len(rows),regimes={g:dict(opportunities=len(rs),
        patterns={p:compare(rs,p,len(rows)) for p in PATTERNS}) for g,rs in groups.items()})


def audit(rows):
    rows=list(rows)
    if not rows:
        raise ValueError("EMPTY_CONTEXT_UNIVERSE")
    for r in rows:
        if (r["regime"] not in REGIMES or r["outcome"] not in ("CALL","PUT","FLAT","MISSING")
            or r["recent_direction"] not in (-1,0,1)
            or any(k not in PATTERNS or d not in ("CALL","PUT") for k,d in r["patterns"].items())):
            raise ValueError("INVALID_CONTEXT_ROW")
    selectors=select(rows)
    return dict(status="DEVELOPMENT_ONLY",all_assets=describe(rows),
                selectors={k:describe(v) for k,v in selectors.items()},
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Controls standardized by asset, UTC day and recent direction within regime",
                             "Only binary strata with both groups contribute; unmatched cases reported",
                             "Selection before pattern filtering, among classified assets only",
                             "Descriptive association, not causal effect or independent inference",
                             "FLAT neutral, MISSING unresolved; all-assets includes simultaneity"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    rows,total=reconcile(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    if total!=20654 or len(rows)!=18974:
        raise ValueError("DEVELOPMENT_CONTEXT_MISMATCH")
    r=audit(rows)
    r["full_universe"]=total
    r["excluded_unclassified"]=total-len(rows)
    print(json.dumps(r,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
