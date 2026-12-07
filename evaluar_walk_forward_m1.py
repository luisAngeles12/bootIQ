"""Research-only prequential M1 evaluation. Never connects to a broker."""
import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from itertools import groupby
from auditoria_causal_m1 import preparar_registros

FEATURES = ("patron", "direccion", "tipo_mercado", "estado_tendencia", "accion_precio")
MODELS = ("M0", "M1", "M2")


def keys(row):
    values = tuple(str(row[k]).strip().upper() for k in FEATURES)
    if not all(values) or values[1] not in {"CALL", "PUT"}:
        raise ValueError("CARACTERISTICAS_INVALIDAS")
    return (("GLOBAL",), values[:2], values)


def evaluate(rows):
    rows = list(rows)
    events = preparar_registros(rows)
    index = {(int(r["fecha_senal"]), r["activo"].strip().upper()): keys(r) for r in rows}
    if any(e[3] not in {"WIN", "LOSS"} for e in events):
        raise ValueError("SOLO_ETIQUETAS_BINARIAS")
    history = defaultdict(Counter)
    pending = []
    predictions = []
    for t, group in groupby(events, key=lambda e: e[0]):
        remaining = []
        for event, kk in pending:
            if event[2] < t:
                for k in kk:
                    history[k][event[3]] += 1
            else:
                remaining.append((event, kk))
        pending = remaining
        for event in group:
            kk = index[(t, event[1])]
            probs = {}
            counts = {}
            for model, k in zip(MODELS, kk):
                c = history[k]
                n = c["WIN"] + c["LOSS"]
                probs[model] = (c["WIN"] + 1) / (n + 2)
                counts[model] = n
            predictions.append({"fecha_senal": t, "activo": event[1],
                                "prob": probs, "n": counts, "label": event[3]})
            pending.append((event, kk))
    return predictions


def metrics(predictions):
    result = {}
    for model in MODELS:
        n = len(predictions)
        if not n:
            result[model] = {"n": 0}
            continue
        pairs = [(r["prob"][model], int(r["label"] == "WIN")) for r in predictions]
        result[model] = {
            "n": n,
            "brier": sum((p-y)**2 for p,y in pairs)/n,
            "log_loss": -sum(y*math.log(p)+(1-y)*math.log1p(-p) for p,y in pairs)/n,
            "mean_probability": sum(p for p,y in pairs)/n,
            "observed_winrate": sum(y for p,y in pairs)/n,
            "cold_start": sum(r["n"][model] == 0 for r in predictions),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True)
    args = parser.parse_args()
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        predictions = evaluate(csv.DictReader(f))
    print(json.dumps({"research_only": True, "strict_cutoff": True,
                      "availability": "signal_plus_60_requires_verified_M1",
                      "smoothing": "Beta(1,1)", "models": metrics(predictions)}, indent=2))


if __name__ == "__main__":
    main()
