"""Offline candidate competition audit. Never executes or changes decisions."""
import argparse
import csv
import json
import math
from collections import Counter
from auditar_geometria_m1 import load_candles
from auditoria_causal_m1 import preparar_registros


def audit(rows, candles):
    rows = list(rows)
    events = preparar_registros(rows)
    index = {(int(r["fecha_senal"]),r["activo"].strip().upper()):r for r in rows}
    counts = Counter()
    for t, asset, _, label in events:
        row = index[t,asset]
        candidates = json.loads(row["resumen_competencia_estrategias"])
        if not isinstance(candidates,list) or not candidates or len(candidates)!=int(row["cantidad_candidatas_evaluadas"]):
            raise ValueError("INCOMPLETE_COMPETITION")
        if any(type(c["seleccionada"]) is not bool for c in candidates):
            raise ValueError("INVALID_SELECTION_FLAG")
        selected = [c for c in candidates if c["seleccionada"]]
        if len(selected)!=1:
            raise ValueError("INVALID_SELECTION_COUNT")
        winner = selected[0]
        if any(not isinstance(c["clave_ranking_v3"],list) or len(c["clave_ranking_v3"])!=6
               or any(type(v) not in (int,float) or not math.isfinite(v) for v in c["clave_ranking_v3"])
               for c in candidates):
            raise ValueError("INVALID_RANK_KEY")
        if max(candidates,key=lambda c:c["clave_ranking_v3"]) is not winner:
            raise ValueError("RANK_MISMATCH")
        if any(c["direccion"].strip().upper() not in {"CALL","PUT"} for c in candidates):
            raise ValueError("INVALID_DIRECTION")
        direction = winner["direccion"].strip().upper()
        if direction != row["direccion"].strip().upper() or winner["patron"] != row["patron"]:
            raise ValueError("SELECTED_IDENTITY_MISMATCH")
        if (asset,t-60) not in candles or (asset,t) not in candles:
            raise ValueError("MISSING_LABEL_CANDLES")
        entry, close = candles[asset,t-60][3], candles[asset,t][3]
        def outcome(d):
            return "WIN" if (close>entry if d=="CALL" else close<entry) else "LOSS"
        if outcome(direction)!=label:
            raise ValueError("LABEL_MISMATCH")
        counts["verified_groups"] += 1
        if row["calidad_mercado"].strip().upper() not in {"NORMAL","LIMPIO"}:
            counts["excluded_quality"] += 1
            continue
        counts["eligible_groups"] += 1
        counts["candidates"] += len(candidates)
        counts["selected_wins"] += label=="WIN"
        if len(candidates)>1:
            counts["competitive_groups"] += 1
        directions = {c["direccion"].strip().upper() for c in candidates}
        if len(directions)==2:
            counts["opposite_direction_groups"] += 1
            counts["opposite_selected_wins"] += label=="WIN"
            counts["opposite_alternative_wins"] += outcome("PUT" if direction=="CALL" else "CALL")=="WIN"
            counts["opposite_flat_groups"] += entry==close
        elif len(candidates)>1:
            counts["same_direction_competitive_groups"] += 1
        counts["oracle_wins"] += any(outcome(d)=="WIN" for d in directions)
    keys = ("verified_groups","excluded_quality","eligible_groups","candidates","selected_wins",
            "competitive_groups","opposite_direction_groups","opposite_selected_wins",
            "opposite_alternative_wins","opposite_flat_groups","same_direction_competitive_groups","oracle_wins")
    report = {k:counts[k] for k in keys}
    report["oracle_extra_wins"] = counts["oracle_wins"]-counts["selected_wins"]
    return {"research_only":True,**report,
            "warning":"Oracle uses future outcomes and is not a predictive strategy. Grouped by asset and minute; hypothetical close-to-close labels only; evaluated candidates only."}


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
