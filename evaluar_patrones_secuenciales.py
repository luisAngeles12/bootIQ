"""Descriptive offline evaluation; no broker, fitting or promotion."""
import argparse
import json
from collections import Counter, defaultdict
from patrones_secuenciales_prospectivos import collect as collect_patterns, PATTERNS
from auditar_variables_prospectivas import collect as collect_features
from auditar_selectores_prospectivos import select, SELECTORS
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from evaluar_validacion_independiente import day_utc

DIRECTIONS=("CALL","PUT")
OUTCOMES=("CALL","PUT","FLAT","MISSING")
REFERENCES=("FOLLOW","INVERSE","CALL","PUT","PERSISTENCE","REVERSAL")
COHORTS=tuple(PATTERNS)+tuple(k+":"+d for k in PATTERNS for d in DIRECTIONS)+("ANY","MULTIPLE")


def reconcile(candles,*,start,end):
    candles=tuple(candles)
    p=collect_patterns(candles,start=start,end=end)
    f=collect_features(candles,start=start,end=end)
    if [(r["asset"],r["signal_ts"]) for r in p]!=[(r["asset"],r["signal_ts"]) for r in f]:
        raise ValueError("PATTERN_LABEL_COHORT_MISMATCH")
    return [dict(a,outcome=b["outcome"],maturity_ts=b["maturity_ts"],
                 recent_direction=int(b["features"]["return1"]>0)-int(b["features"]["return1"]<0))
            for a,b in zip(p,f)]


def direction(row,cohort):
    p=row["patterns"]
    if cohort in ("ANY","MULTIPLE"):
        if len(p)<(2 if cohort=="MULTIPLE" else 1) or len(set(p.values()))!=1:
            return None
        return next(iter(p.values()))
    k,_,d=cohort.partition(":")
    action=p.get(k)
    return action if not d or d==action else None


def actions(row,follow):
    recent={1:"CALL",-1:"PUT",0:None}[row["recent_direction"]]
    opposite=lambda d: "PUT" if d=="CALL" else "CALL" if d=="PUT" else None
    return dict(FOLLOW=follow,INVERSE=opposite(follow),CALL="CALL",PUT="PUT",
                PERSISTENCE=recent,REVERSAL=opposite(recent))


def stats(pairs,denominator):
    counts=Counter("SKIP" if a is None else o if o in ("FLAT","MISSING") else
                   "WIN" if a==o else "LOSS" for a,o in pairs)
    w,l=counts["WIN"],counts["LOSS"]
    n=w+l
    selected=len(pairs)-counts["SKIP"]
    return dict(n=n,wins=w,losses=l,flat=counts["FLAT"],missing=counts["MISSING"],
                skipped=counts["SKIP"],selected=selected,
                coverage=selected/denominator if denominator else None,
                winrate=w/n if n else None,pnl83=(83*w-100*l)/100,
                pnl75=(75*w-100*l)/100)


def summarize(rows):
    report={}
    for cohort in COHORTS:
        matched=[]
        for r in rows:
            d=direction(r,cohort)
            if d is not None:
                matched.append((r,actions(r,d)))
        report[cohort]=dict(opportunities=len(matched),
            models={name:stats([(a[name],r["outcome"]) for r,a in matched],len(rows))
                    for name in REFERENCES})
    return report


def describe(rows):
    by_day,by_asset=defaultdict(list),defaultdict(list)
    for r in rows:
        by_day[day_utc(r["signal_ts"])].append(r)
        by_asset[r["asset"]].append(r)
    return dict(opportunities=len(rows),overall=summarize(rows),
                by_day={k:summarize(v) for k,v in sorted(by_day.items())},
                by_asset={k:summarize(v) for k,v in sorted(by_asset.items())})


def audit(rows):
    rows=list(rows)
    if not rows:
        raise ValueError("EMPTY_PATTERN_UNIVERSE")
    for r in rows:
        if (r["outcome"] not in OUTCOMES or r["maturity_ts"]!=r["signal_ts"]+60
            or r["recent_direction"] not in (-1,0,1)
            or any(k not in PATTERNS or d not in DIRECTIONS for k,d in r["patterns"].items())):
            raise ValueError("INVALID_PATTERN_ROW")
    selectors=select(rows)
    return dict(status="DEVELOPMENT_ONLY",opportunities=len(rows),
                outcomes=dict(Counter(r["outcome"] for r in rows)),
                all_assets=describe(rows),
                selectors={k:describe(v) for k,v in selectors.items()},
                conflicts=sum(len(set(r["patterns"].values()))>1 for r in rows),
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Selectors choose one available asset per minute before pattern filtering",
                             "FOLLOW and INVERSE use identical cohorts; persistence/reversal may abstain",
                             "ANY and MULTIPLE abstain on opposing patterns",
                             "All-asset totals include simultaneous observations; cohorts overlap",
                             "FLAT neutral, MISSING unresolved; close-to-close hypothetical PnL",
                             "Reused development data; no inference or promotion"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    rows=reconcile(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    r=audit(rows)
    expected=(2390,1498,834,1229,1184,1206,719,779,404,430,615,614,5456,473)
    if (len(rows)!=20654 or r["outcomes"]!={"CALL":10151,"PUT":10220,"FLAT":274,"MISSING":9}
        or tuple(r["all_assets"]["overall"][k]["opportunities"] for k in COHORTS)!=expected
        or r["conflicts"]!=0):
        raise ValueError("DEVELOPMENT_PATTERN_RECONCILIATION_FAILED")
    print(json.dumps(r,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
