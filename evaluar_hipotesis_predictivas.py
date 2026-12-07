"""Offline research only. Frozen hypotheses; never authorizes trades."""
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

FIELDS = {"fecha_senal", "activo", "direccion", "prioridad", "accion_precio",
          "a_favor_tendencia", "resultado_hipotetico", "calidad_mercado"}


def evaluate(rows, payout=0.83):
    if not 0 < payout <= 1:
        raise ValueError("invalid payout")
    groups = {k: [] for k in ("base", "A", "B", "C", "union")}
    seen = set()
    for r in rows:
        if not FIELDS <= r.keys():
            raise ValueError("missing required columns")
        ts = int(r["fecha_senal"])
        key = (ts, r["activo"])
        if key in seen:
            raise ValueError("duplicate asset and signal minute")
        seen.add(key)
        if r["calidad_mercado"].upper() not in {"NORMAL", "LIMPIO"}:
            continue
        result = r["resultado_hipotetico"].upper()
        if result not in {"WIN", "LOSS", "DRAW"}:
            raise ValueError("unsupported outcome")
        trend = str(r["a_favor_tendencia"]).lower()
        if trend not in {"true", "false", "1", "0"}:
            raise ValueError("invalid trend flag")
        trend = trend in {"true", "1"}
        p4 = int(r["prioridad"]) == 4
        direction = r["direccion"].lower()
        action = r["accion_precio"]
        a = direction == "put" and action == "PUT_SOPORTE_CERCA_SIN_RUPTURA" and p4
        b = trend and p4
        c = direction == "call" and action == "CALL_ZONA_NEUTRA" and trend
        item = (ts, r["activo"], result)
        for name, match in (("base", True), ("A", a), ("B", b), ("C", c), ("union", a or b or c)):
            if match:
                groups[name].append(item)

    def stats(items):
        w = sum(i[2] == "WIN" for i in items)
        l = sum(i[2] == "LOSS" for i in items)
        return {"n": len(items), "wins": w, "losses": l, "draws": len(items)-w-l,
                "wr": round(100*w/(w+l), 4) if w+l else None,
                "pnl_units": round(w*payout-l, 4)}

    output = {}
    for name, items in groups.items():
        items.sort()
        days = {}
        assets = {}
        for item in items:
            day = datetime.fromtimestamp(item[0], timezone.utc).date().isoformat()
            days.setdefault(day, []).append(item)
            assets.setdefault(item[1], []).append(item)
        blocks = [stats(items[i:i+20]) for i in range(0, len(items)-19, 20)]
        output[name] = {**stats(items), "by_day_utc": {k: stats(v) for k,v in days.items()},
                        "by_asset": {k: stats(v) for k,v in assets.items()},
                        "complete_blocks20": blocks,
                        "blocks20_pass": sum(b["wins"] >= 12 and b["pnl_units"] > 0 for b in blocks),
                        "remainder": stats(items[len(blocks)*20:])}
    return {"research_only": True, "payout_assumed": payout, "models": output}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", required=True, type=Path)
    p.add_argument("--partition", required=True, choices=["train", "validation", "oos"])
    p.add_argument("--payout", type=float, default=0.83)
    args = p.parse_args()
    with args.csv.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not FIELDS <= set(reader.fieldnames or []):
            raise ValueError("missing required columns")
        result = evaluate(reader, args.payout)
    result["declared_partition"] = args.partition
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
