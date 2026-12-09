"""Descriptive stability audit of the complete fixed contextual family."""
import argparse
import json
from collections import defaultdict
from evaluar_patrones_contextuales import reconcile, audit as context_audit, REGIMES, PATTERNS
from evaluar_patrones_secuenciales import stats
from auditar_selectores_prospectivos import select
from ejecutar_investigacion_prospectiva import load_development, FRONTERA, CORTE_DESARROLLO
from evaluar_validacion_independiente import day_utc

MIN_BINARY=200
MIN_DAYS=20
MIN_COVERAGE=.05
MODELS=("PERSISTENCE","REVERSAL")


def describe(rows,denominator,days,assets):
    def evaluate(rs):
        return stats([(r["action"],r["outcome"]) for r in rs],denominator)
    overall=evaluate(rows)
    daily={d:evaluate([r for r in rows if day_utc(r["signal_ts"])==d]) for d in days}
    per_asset={a:evaluate([r for r in rows if r["asset"]==a]) for a in assets}
    for partition in (daily,per_asset):
        for k in ("wins","losses","flat","missing","selected","n"):
            if sum(s[k] for s in partition.values())!=overall[k]:
                raise ValueError("STABILITY_RECONCILIATION_FAILED")
    active=[s for s in daily.values() if s["n"]]
    minutes=len({r["signal_ts"] for r in rows})
    return dict(overall=overall,by_day=daily,by_asset=per_asset,
                active_binary_days=len(active),
                positive_both_days=sum(s["pnl83"]>0 and s["pnl75"]>0 for s in active),
                max_asset_binary_share=max((s["n"]/overall["n"] for s in per_asset.values()),default=0.) if overall["n"] else None,
                max_day_win_share=max((s["wins"]/overall["wins"] for s in daily.values()),default=0.) if overall["wins"] else None,
                unique_selected_minutes=minutes,simultaneous_excess=len(rows)-minutes,
                sample_shortfall=max(0,MIN_BINARY-overall["n"]),
                days_shortfall=max(0,MIN_DAYS-len(days)))


def audit(rows):
    rows=list(rows)
    previous=context_audit(rows)
    selectors=select(rows)
    universes={"ALL_ASSETS":rows,**selectors}
    reports={}
    for name,rs in universes.items():
        days=sorted({day_utc(r["signal_ts"]) for r in rs})
        assets=sorted({r["asset"] for r in rs})
        original=previous["all_assets"] if name=="ALL_ASSETS" else previous["selectors"][name]
        combinations={}
        for regime in REGIMES:
            for pattern in PATTERNS:
                eligible=[r for r in rs if r["regime"]==regime and pattern in r["patterns"] and r["recent_direction"]]
                for model in MODELS:
                    selected=[dict(r,action="CALL" if (r["recent_direction"]>0)==(model=="PERSISTENCE") else "PUT") for r in eligible]
                    s=describe(selected,len(rs),days,assets)
                    baseline=original["regimes"][regime]["patterns"][pattern]["models"][model]["present"]
                    for k in ("n","wins","losses","flat","missing","selected","pnl83","pnl75","coverage"):
                        if s["overall"][k]!=baseline[k]:
                            raise ValueError("PRIOR_REPORT_MISMATCH")
                    if name!="ALL_ASSETS" and s["simultaneous_excess"]:
                        raise ValueError("SIMULTANEOUS_SELECTOR")
                    combinations[regime+":"+pattern+":"+model]=s
        reports[name]=dict(opportunities=len(rs),days=days,combinations=combinations)
    sensitivity={}
    for key in reports["ALL_ASSETS"]["combinations"]:
        ss=[reports[n]["combinations"][key] for n in selectors]
        sensitivity[key]=dict(positive_both_selectors=sum(s["overall"]["pnl83"]>0 and s["overall"]["pnl75"]>0 for s in ss),
            target_selectors=sum(s["overall"]["n"]>=MIN_BINARY and s["overall"]["winrate"]>=.60 and s["overall"]["coverage"]>=MIN_COVERAGE and s["overall"]["pnl83"]>0 and s["overall"]["pnl75"]>0 for s in ss),
            minimum_binary=min(s["overall"]["n"] for s in ss))
    return dict(status="DEVELOPMENT_ONLY",universes=reports,sensitivity=sensitivity,
                inference_status="NOT_TESTED",evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Calendar days observed in development, not independent validation days",
                             "Selector coverage uses selected actions including FLAT/MISSING, not final protocol binary coverage",
                             "All-assets counts can include simultaneous observations",
                             "No extrapolation of sample arrival rates or statistical significance"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    rows,total=reconcile(load_development(args.source),start=FRONTERA,end=CORTE_DESARROLLO)
    if total!=20654 or len(rows)!=18974:
        raise ValueError("DEVELOPMENT_CONTEXT_MISMATCH")
    r=audit(rows)
    if any(len(r["universes"][k]["combinations"])!=96 for k in r["universes"]):
        raise ValueError("FAMILY_MISMATCH")
    print(json.dumps(r,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
