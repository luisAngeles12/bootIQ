"""Exploratory TRAIN-only audit of raw M1 candle geometry. No trading."""
import argparse
import csv
import json
import math
from pathlib import Path
from collections import defaultdict
from auditoria_causal_m1 import preparar_registros
from diagnosticar_walk_forward_m1 import auc

FEATURES = ("body_fraction", "upper_wick_fraction", "lower_wick_fraction",
            "directional_close_position", "directional_return_3",
            "directional_return_10", "relative_range_10")


def load_candles(directory):
    candles = {}
    for path in sorted(Path(directory).glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                key = (r["activo"].strip().upper(), int(r["from"]))
                o,h,l,c = (float(r[k]) for k in ("open","max","min","close"))
                if key in candles or key[1] % 60 or not all(math.isfinite(v) for v in (o,h,l,c)):
                    raise ValueError("INVALID_OR_DUPLICATE_CANDLE")
                if l <= 0 or l > min(o,c) or h < max(o,c):
                    raise ValueError("INVALID_OHLC")
                candles[key] = (o,h,l,c)
    if not candles:
        raise ValueError("NO_CANDLES")
    return candles


def features(candles, asset, t, direction):
    if direction not in ("CALL","PUT"):
        raise ValueError("INVALID_DIRECTION")
    sign = 1 if direction == "CALL" else -1
    history = [candles.get((asset,t-60*i)) for i in range(1,12)]
    if any(v is None for v in history):
        return None
    o,h,l,c = history[0]
    span = h-l
    average = sum(v[1]-v[2] for v in history[1:])/10
    return dict(body_fraction=abs(c-o)/span if span else None,
                upper_wick_fraction=(h-max(o,c))/span if span else None,
                lower_wick_fraction=(min(o,c)-l)/span if span else None,
                directional_close_position=((c-l) if sign==1 else (h-c))/span if span else None,
                directional_return_3=sign*(c/history[3][3]-1),
                directional_return_10=sign*(c/history[10][3]-1),
                relative_range_10=span/average if average else None)


def audit(rows, candles):
    rows = list(rows)
    events = preparar_registros(rows)
    index = {(int(r["fecha_senal"]),r["activo"].strip().upper()): r for r in rows}
    data = defaultdict(list)
    days = defaultdict(list)
    excluded = 0
    for t,asset,_,label in events:
        r = index[(t,asset)]
        if r["calidad_mercado"].strip().upper() not in {"NORMAL","LIMPIO"}:
            continue
        if label not in {"WIN","LOSS"}:
            raise ValueError("INVALID_BINARY_LABEL")
        direction = r["direccion"].strip().upper()
        x = features(candles,asset,t,direction)
        if x is None:
            excluded += 1
            continue
        from datetime import datetime, timezone
        day = datetime.fromtimestamp(t,timezone.utc).date().isoformat()
        for k,v in x.items():
            if v is not None:
                pair = (v,int(label=="WIN"))
                data[k].append(pair)
                days[(k,day)].append(pair)
    return {"research_only":True,"signals":len(events),"missing_history":excluded,
            "features":{k:{"n":len(data[k]),"auc_raw":auc(data[k]),
                           "by_day_utc":{d:{"n":len(v),"auc_raw":auc(v)}
                                         for (f,d),v in sorted(days.items()) if f==k}}
                        for k in FEATURES},
            "warning":"Exploratory associations only; no fitted thresholds, significance or independent validation."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",required=True)
    p.add_argument("--candles",required=True)
    args=p.parse_args()
    with open(args.csv,encoding="utf-8-sig",newline="") as f:
        result=audit(csv.DictReader(f),load_candles(args.candles))
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
