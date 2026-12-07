"""Offline descriptive diagnostics; not an execution or selection engine."""
import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from itertools import groupby
from evaluar_walk_forward_m1 import evaluate, metrics, MODELS

CUTOFFS = (0.55, 0.60, 0.65)


def auc(pairs):
    ordered = sorted(pairs)
    positives = sum(y for _, y in ordered)
    negatives = len(ordered) - positives
    if not positives or not negatives:
        return None
    rank_sum = 0.0
    offset = 0
    for _, group in groupby(ordered, key=lambda x: x[0]):
        g = list(group)
        rank_sum += sum(y for _, y in g) * (offset + (len(g) + 1) / 2)
        offset += len(g)
    return (rank_sum - positives * (positives + 1) / 2) / (positives * negatives)


def summary(rows, payout):
    n = len(rows)
    wins = sum(r["label"] == "WIN" for r in rows)
    return {"n": n, "wins": wins, "losses": n-wins,
            "winrate": wins/n if n else None,
            "pnl_units": round(wins*payout-(n-wins), 10)}


def diagnose(rows, payout=0.83):
    if not math.isfinite(payout) or not 0 < payout <= 1:
        raise ValueError("INVALID_PAYOUT")
    rows = list(rows)
    quality = {(int(r["fecha_senal"]), r["activo"].strip().upper()):
               r["calidad_mercado"].strip().upper() for r in rows}
    predictions = evaluate(rows)
    eligible = [r for r in predictions
                if quality[(r["fecha_senal"], r["activo"])] in {"NORMAL", "LIMPIO"}]
    report = {}
    for model in MODELS:
        pairs = [(r["prob"][model], int(r["label"] == "WIN")) for r in eligible]
        buckets = defaultdict(list)
        for p, y in pairs:
            buckets[min(9, int(p*10))].append((p,y))
        calibration = [{"bin": i, "n": len(b),
                        "mean_p": sum(p for p,y in b)/len(b),
                        "observed": sum(y for p,y in b)/len(b)}
                       for i,b in sorted(buckets.items())]
        cuts = {}
        for threshold in CUTOFFS:
            selected = [r for r in eligible if r["prob"][model] >= threshold]
            blocks = [summary(selected[i:i+20], payout)
                      for i in range(0, len(selected)-19, 20)]
            daily, assets = defaultdict(list), defaultdict(list)
            for r in selected:
                day = datetime.fromtimestamp(r["fecha_senal"], timezone.utc).date().isoformat()
                daily[day].append(r)
                assets[r["activo"]].append(r)
            cuts[str(threshold)] = {
                **summary(selected, payout),
                "coverage": len(selected)/len(eligible) if eligible else None,
                "blocks20": blocks,
                "blocks_pass": sum(b["wins"] >= 12 and b["pnl_units"] > 0 for b in blocks),
                "remainder": summary(selected[len(blocks)*20:], payout),
                "by_day_utc": {k: summary(v,payout) for k,v in sorted(daily.items())},
                "by_asset": {k: summary(v,payout) for k,v in sorted(assets.items())}}
        report[model] = {"auc": auc(pairs), "calibration": calibration,
                         "ece": sum(b["n"]*abs(b["mean_p"]-b["observed"]) for b in calibration)/len(pairs) if pairs else None,
                         "fixed_cutoffs": cuts}
    return {"research_only": True, "payout_assumption": payout,
            "all_signals": len(predictions), "eligible_signals": len(eligible),
            "baseline": summary(eligible,payout), "probability_metrics_all": metrics(predictions),
            "diagnostics_eligible": report,
            "warning": "Descriptive hypothetical labels; training history includes all input rows; no execution parity or independent validation."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True)
    parser.add_argument("--payout", type=float, default=.83)
    args = parser.parse_args()
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        report = diagnose(csv.DictReader(f), args.payout)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
