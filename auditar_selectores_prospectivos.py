"""Development-only selector sensitivity. No selection by score or outcome."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from evaluar_regimenes_prospectivos import reconcile, groups, summarize, REGIMES, REFERENCES, MODELS
from auditar_variables_prospectivas import collect
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from evaluar_validacion_independiente import day_utc

SEED=6107
FORECAST_SHA="be760da0862a20b095936f8b659fc57a5eb27131f1fda953846e7c9585401ff7"
SELECTORS=("S0","S1","S2","S3")


def select(rows):
    by_time=defaultdict(list)
    seen=set()
    for r in rows:
        a,t=r["asset"],r["signal_ts"]
        if not isinstance(a,str) or not a or type(t) is not int or t%60 or (a,t) in seen:
            raise ValueError("INVALID_SELECTOR_ID")
        seen.add((a,t))
        by_time[t].append(r)
    if not by_time:
        raise ValueError("EMPTY_SELECTOR_UNIVERSE")
    result={k:[] for k in SELECTORS}
    for t,rs in sorted(by_time.items()):
        rs=sorted(rs,key=lambda r:r["asset"])
        result["S0"].append(rs[0])
        result["S1"].append(rs[-1])
        result["S2"].append(rs[(t//60)%len(rs)])
        result["S3"].append(min(rs,key=lambda r:(hashlib.sha256(
            f'{SEED}:{t}:{r["asset"]}'.encode("utf-8")).digest(),r["asset"])))
    return result


def describe(rows):
    by_day=defaultdict(list)
    for r in rows:
        by_day[day_utc(r["signal_ts"])].append(r)
    return dict(overall=summarize(rows),regimes=groups(rows),
                asset_counts=dict(sorted(Counter(r["asset"] for r in rows).items())),
                by_day={k:groups(v) for k,v in sorted(by_day.items())})


def audit(rows):
    rows=list(rows)
    selected=select(rows)
    reports={k:describe(v) for k,v in selected.items()}
    by_asset=defaultdict(list)
    for r in rows:
        by_asset[r["asset"]].append(r)
    minutes=len({r["signal_ts"] for r in rows})
    if any(len(v)!=minutes for v in selected.values()):
        raise ValueError("SELECTOR_COVERAGE_MISMATCH")
    sensitivity={}
    for regime in REGIMES:
        for model in REFERENCES:
            stats={k:reports[k]["regimes"][regime]["models"][model] for k in SELECTORS}
            winrates=[s["accuracy"] for s in stats.values() if s["accuracy"] is not None]
            sensitivity[regime+":"+model]=dict(
                selectors={k:dict(n=s["n"],accuracy=s["accuracy"],pnl83=s["pnl83"],pnl75=s["pnl75"],
                                 coverage_total_minutes=s["selected"]/minutes)
                           for k,s in stats.items()},
                min_winrate=min(winrates) if winrates else None,
                max_winrate=max(winrates) if winrates else None,
                positive_both=sum(s["pnl83"]>0 and s["pnl75"]>0 for s in stats.values()),
                at_least_60=sum(s["accuracy"] is not None and s["accuracy"]>=.60 for s in stats.values()),
                sample_at_least_200=sum(s["n"]>=200 for s in stats.values()))
    return dict(status="DEVELOPMENT_ONLY",opportunities=len(rows),minutes=minutes,
                seed=SEED,selectors=reports,by_asset={a:describe(v) for a,v in sorted(by_asset.items())},
                sensitivity=sensitivity,evaluation_sealed=True,authorizes_trades=False,
                authorizes_learning=False,
                limitations=["Selectors share observations and are not independent tests",
                             "Rotation uses absolute UTC minute modulo available asset count",
                             "Hash selector is deterministic, not optimized",
                             "Regime composition differs across selectors; descriptive sensitivity only",
                             "No independent evaluation or production TOP20 change"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    p.add_argument("--predictions",default="walk_forward_desarrollo_v1.json")
    args=p.parse_args()
    raw=Path(args.predictions).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FORECAST_SHA:
        raise ValueError("FORECAST_HASH_MISMATCH")
    source=json.loads(raw.decode("utf-8"))
    if (source.get("status")!="DEVELOPMENT_ONLY" or source.get("evaluation_sealed") is not True
        or source.get("authorizes_trades") is not False or source.get("authorizes_learning") is not False
        or source.get("models")!=list(MODELS)):
        raise ValueError("INVALID_FORECAST_REPORT")
    rows=collect(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    matched,classified,predictions=reconcile(rows,source["predictions"],start=FRONTERA,end=CORTE_DESARROLLO)
    report=audit(matched)
    if (len(rows),classified,predictions,len(matched),report["minutes"])!=(20654,18974,20279,18974,4072):
        raise ValueError("DEVELOPMENT_SELECTOR_RECONCILIATION_FAILED")
    s0=report["selectors"]["S0"]["overall"]
    if s0["outcomes"]!={"CALL":1998,"PUT":1968,"FLAT":103,"MISSING":3}:
        raise ValueError("S0_REFERENCE_MISMATCH")
    report["prediction_sha256"]=FORECAST_SHA
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
