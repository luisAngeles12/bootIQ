"""Cross-source development diagnostic; no selection, training or orders.

Contrast historical M1 and causal replay ONLY on common asset/regime/direction
strata. Weight each supported stratum by the smaller binary sample. Report
unmatched counts and all low-support strata; this is not independent evidence.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from auditar_repetibilidad_contextual import audit as repeatability
from auditar_robustez_familias_intravela import summary
from cribar_compresion_m1 import ASSETS, LABELS
from comparar_familias_intravela_desarrollo import REPLAY_BUDGETS_MS

REGIMES=("RANGO","MIXTO","TENDENCIA_ALCISTA","TENDENCIA_BAJISTA")
DIRECTIONS=("call","put")
MIN_BINARY=20
BUDGET="100"
DIMENSIONS=(("asset",),("regime",),("direction",),("asset","regime","direction"))


def sealed(r,status):
    if (r.get("status")!=status or r.get("authorizes_trades") is not False
        or r.get("authorizes_learning") is not False or r.get("evaluation_sealed") is not True):
        raise ValueError("UNSAFE_REPORT")


def valid_row(s,asset,start,end):
    if (s["asset"]!=asset or asset not in ASSETS or s["regime"] not in REGIMES
        or s["direction"] not in DIRECTIONS or type(s["minute"]) is not int
        or s["minute"]%60 or not start<=s["minute"]<=end):
        raise ValueError("INVALID_SIGNAL")


def historical(reports):
    if not reports: raise ValueError("NO_HISTORICAL_REPORTS")
    result=defaultdict(list)
    names=set(reports[0]["families"])
    hashes=set()
    assets=set()
    for r in reports:
        sealed(r,"DEVELOPMENT_M1_PROXY_ONLY")
        if r["csv_sha256"] in hashes or r["asset"] in assets:
            raise ValueError("DUPLICATE_HISTORICAL_SOURCE")
        hashes.add(r["csv_sha256"]);assets.add(r["asset"])
        if set(r["families"])!=names: raise ValueError("MIXED_HISTORICAL_UNIVERSE")
        for name,group in r["families"].items():
            seen=set()
            for s in group["signals"]:
                valid_row(s,r["asset"],r["first_minute"],r["last_minute"])
                if s["minute"] in seen: raise ValueError("DUPLICATE_HISTORICAL_SIGNAL")
                seen.add(s["minute"])
                if s["label"] not in LABELS: raise ValueError("INVALID_LABEL")
                result[name].append(dict(s,labels={BUDGET:s["label"]}))
            if dict(Counter(s["label"] for s in group["signals"]))!=group["counts"]:
                raise ValueError("HISTORICAL_TOTAL_MISMATCH")
            if len(seen)>r["coverage"].get("evaluated",0):
                raise ValueError("HISTORICAL_COVERAGE_MISMATCH")
            result.setdefault(name,[])
    return result,assets


def causal(reports):
    repeatability(reports) # existing seal, session separation and totals checks
    result=defaultdict(list)
    for r in reports:
        w=r["windows"]["24"]
        start,end=(v//60_000_000_000*60 for v in r["market_event_span_ns"])
        seen=set()
        for s in w["signals"]:
            valid_row(s,s["asset"],start,end)
            if (s["detector"] not in w["detectors"] or set(s["labels"])!={str(b) for b in REPLAY_BUDGETS_MS}
                or any(x not in LABELS for x in s["labels"].values())):
                raise ValueError("INVALID_CAUSAL_SIGNAL")
            key=(s["detector"],s["asset"],s["minute"])
            if key in seen: raise ValueError("DUPLICATE_CAUSAL_SIGNAL")
            seen.add(key)
            result[s["detector"]].append(dict(s,session=r["session"]))
        for n in w["detectors"]: result.setdefault(n,[])
    return result


def contrasts(historical_rows,causal_rows,dimensions,*,sessions=None):
    if sessions is None:
        sessions=sorted({s["session"] for s in causal_rows})
    sides=[]
    for rows in (historical_rows,causal_rows):
        groups=defaultdict(list)
        for s in rows: groups[tuple(s[k] for k in dimensions)].append(s)
        sides.append(groups)
    h,c=sides
    strata=[]
    weighted_h=weighted_c=weight=0
    supported_h=supported_c=0
    for key in sorted(h.keys()|c.keys()):
        a,b=summary(h[key]),summary(c[key])
        support=min(a["binary_count"],b["binary_count"])
        eligible=support>=MIN_BINARY
        strata.append(dict(context=dict(zip(dimensions,key)),historical=a,causal=b,
                           support="COUNTS_AT_LEAST_20_BOTH" if eligible else "INSUFFICIENT",
                           causal_by_session={session:summary([s for s in c[key] if s["session"]==session])
                                              for session in sessions}))
        if eligible:
            weight+=support
            weighted_h+=support*a["match_fraction"]
            weighted_c+=support*b["match_fraction"]
            supported_h+=a["binary_count"];supported_c+=b["binary_count"]
    return dict(strata=strata,supported_strata=sum(s["support"]=="COUNTS_AT_LEAST_20_BOTH" for s in strata),
                weight=weight,historical_binary_supported=supported_h,causal_binary_supported=supported_c,
                historical_standardized=weighted_h/weight if weight else None,
                causal_standardized=weighted_c/weight if weight else None,
                historical_binary_excluded=summary(historical_rows)["binary_count"]-supported_h,
                causal_binary_excluded=summary(causal_rows)["binary_count"]-supported_c)


def audit(historical_reports,causal_reports):
    h,assets=historical(historical_reports)
    c=causal(causal_reports)
    if not set(h)<=set(c): raise ValueError("MISSING_CAUSAL_FAMILY")
    # Require strictly separated chronological source epochs. No merging labels.
    if (max(r["last_minute"] for r in historical_reports)+60)*1_000_000_000>min(r["market_event_span_ns"][0] for r in causal_reports):
        raise ValueError("SOURCE_EPOCH_OVERLAP")
    out={}
    for n in sorted(h):
        shared=[s for s in c[n] if s["asset"] in assets]
        out[n]=dict(historical=summary(h[n]),causal_all_assets=summary(c[n]),
                    causal_common_assets=summary(shared),
                    causal_other_assets=summary([s for s in c[n] if s["asset"] not in assets]),
                    contrasts={"+".join(d):contrasts(h[n],shared,d,sessions=sorted(r["session"] for r in causal_reports)) for d in DIMENSIONS})
    return dict(status="DEVELOPMENT_CONTEXT_STABILITY_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,minimum_binary_per_source_stratum=MIN_BINARY,
                common_asset_scope=sorted(assets),detectors=out,
                limitations=["Derived reports, not a substitute for original manifests or CSV hashes",
                             "Support counts do not establish independent evidence; no selection or optimisation",
                             "Source and epoch confounded; labels M1 open-close vs causal 100ms",
                             "Each dimension has distinct support; do not pool standardized results"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,nargs="+",required=True)
    p.add_argument("--causal",type=Path,nargs="+",required=True)
    args=p.parse_args()
    def read(paths):
        raws=[p.read_bytes() for p in paths]
        return [json.loads(x) for x in raws],[hashlib.sha256(x).hexdigest() for x in raws]
    h,hh=read(args.historical);c,ch=read(args.causal)
    r=audit(h,c)
    r["derived_report_sha256"]=dict(historical=hh,causal=ch)
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":main()
