"""Multiplicity utilities for research; never infer p-values from descriptive blocks."""
import math
import json
import argparse
from auditar_estabilidad_condicionada import audit, MIN_DAYS
from auditar_dependencia_condicionada import contexts, FAMILIES
from ejecutar_investigacion_prospectiva import load_development

ALPHA=.05
EXPECTED=tuple(sorted(f"{family}:{level}:{direction}"
    for family,levels in FAMILIES.items() for level in levels
    for direction in ("persistence","reversal")))


def holm(pvalues, expected):
    """Adjust an entire declared family of valid marginal p-values."""
    expected=tuple(expected)
    if not expected or len(set(expected))!=len(expected) or set(pvalues)!=set(expected):
        raise ValueError("INCOMPLETE_HYPOTHESIS_FAMILY")
    for p in pvalues.values():
        if isinstance(p,bool) or not isinstance(p,(int,float)) or not math.isfinite(p) or not 0<=p<=1:
            raise ValueError("INVALID_P_VALUE")
    ordered=sorted(pvalues.items(),key=lambda kv:(kv[1],kv[0]))
    result={}
    running=0.
    for i,(key,p) in enumerate(ordered):
        running=max(running,min(1.,(len(ordered)-i)*p))
        result[key]=running
    return result


def review(report):
    keys={f"{k}:{d}" for k in report["contexts"] for d in ("persistence","reversal")}
    if keys!=set(EXPECTED) or report["directional_hypotheses"]!=len(EXPECTED):
        raise ValueError("INCOMPLETE_HYPOTHESIS_FAMILY")
    if (report["status"]!="DEVELOPMENT_ONLY" or report["evaluation_sealed"] is not True
        or report["authorizes_trades"] is not False or report["authorizes_learning"] is not False):
        raise ValueError("UNSAFE_REPORT")
    if report["p_values"] is not None or report["adjusted_p_values"] is not None:
        raise ValueError("UNVERIFIED_INFERENCE")
    days=len(set(report["days"]))
    results={}
    for key,s in sorted(report["contexts"].items()):
        for d in ("persistence","reversal"):
            results[key+":"+d]=dict(binary=s["overall"]["binary"],
                winrate=s["overall"][d],pnl83=s[d+"_pnl83"],pnl75=s[d+"_pnl75"],
                economic_positive=s[d+"_pnl83"]>0 and s[d+"_pnl75"]>0,
                raw_p=None,holm_p=None,significance="NOT_TESTED")
    return dict(status="DEVELOPMENT_ONLY",hypotheses=results,family_size=len(EXPECTED),
        days=days,min_days=MIN_DAYS,alpha=ALPHA,adjustment="HOLM",
        inference_status="INSUFFICIENT_DAYS" if days<MIN_DAYS else "VALID_MARGINAL_TEST_REQUIRED",
        economic_positive_count=sum(s["economic_positive"] for s in results.values()),
        rejected_statistically=None,evaluation_sealed=True,authorizes_trades=False,
        authorizes_learning=False,
        limitations=["Holm requires valid marginal p-values; none are available",
                     "Twenty days is a minimum protocol gate, not proof of independence",
                     "Family covers the 24 conditional directions only, not all prior searches",
                     "No candidate promotion"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    print(json.dumps(review(audit(contexts(load_development(args.source)))),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
