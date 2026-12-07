"""Matched-cohort descriptive diagnostics only; no execution or fitting changes."""
import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from evaluar_logistica_m1 import evaluate as logistic, metrics
from evaluar_walk_forward_m1 import evaluate as historical, MODELS
from auditar_geometria_m1 import load_candles
from diagnosticar_walk_forward_m1 import summary, CUTOFFS


def compare(rows, candles, payout=.83):
    if not math.isfinite(payout) or not 0 < payout <= 1:
        raise ValueError("INVALID_PAYOUT")
    rows = list(rows)
    m5, complete = logistic(rows, candles)
    old = {(r["fecha_senal"], r["activo"]): r for r in historical(rows)}
    cohort = []
    for r in m5:
        other = old[r["t"], r["asset"]]
        if int(other["label"] == "WIN") != r["y"]:
            raise ValueError("LABEL_MISMATCH")
        cohort.append({**r, **other["prob"], "M5": r["p"],
                       "label": other["label"],
                       "day": datetime.fromtimestamp(r["t"], timezone.utc).date().isoformat()})
    report = {}
    for model in MODELS + ("M5", "base"):
        bins, days, assets = defaultdict(list), defaultdict(list), defaultdict(list)
        for r in cohort:
            bins[min(9,int(r[model]*10))].append(r)
            days[r["day"]].append(r)
            assets[r["asset"]].append(r)
        calibration = [{"bin":i,"n":len(g),"mean_p":sum(r[model] for r in g)/len(g),
                        "observed":sum(r["y"] for r in g)/len(g)}
                       for i,g in sorted(bins.items())]
        cuts = {}
        for threshold in CUTOFFS:
            selected = [r for r in cohort if r[model] >= threshold]
            blocks = [summary(selected[i:i+20],payout)
                      for i in range(0,len(selected)-19,20)]
            cuts[str(threshold)] = {**summary(selected,payout),
                "coverage":len(selected)/len(cohort) if cohort else None,
                "blocks20":blocks,
                "blocks_pass":sum(b["wins"]>=12 and b["pnl_units"]>0 for b in blocks),
                "remainder":summary(selected[20*len(blocks):],payout)}
        report[model] = {**metrics(cohort,model),
            "calibration":calibration,
            "ece":sum(b["n"]*abs(b["mean_p"]-b["observed"]) for b in calibration)/len(cohort) if cohort else None,
            "by_day":{k:metrics(v,model) for k,v in sorted(days.items())},
            "by_asset":{k:metrics(v,model) for k,v in sorted(assets.items())},
            "fixed_cutoffs":cuts}
    return {"research_only":True,"input_n":len(rows),"complete_n":complete,
            "matched_n":len(cohort),"payout_assumption":payout,
            "baseline":summary(cohort,payout),"models":report,
            "warning":"Same evaluation cohort, different update schedules; exploratory TRAIN only; no execution parity."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",required=True)
    p.add_argument("--candles",required=True)
    p.add_argument("--payout",type=float,default=.83)
    args=p.parse_args()
    with open(args.csv,encoding="utf-8-sig",newline="") as f:
        result=compare(csv.DictReader(f),load_candles(args.candles),args.payout)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
