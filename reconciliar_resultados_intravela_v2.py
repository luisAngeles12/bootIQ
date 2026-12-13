"""Offline reconciliation of captured intravela candles with later intravela closes.

Development-only. It uses no broker settlement, payout, fill or order result.
"""
import argparse
import json
from collections import Counter, defaultdict

from almacenar_intravela_v2 import verify, open_segment
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_rechazo_mecha_v1 import rechazo_mecha
from estrategia_rechazo_mecha_v2 import rechazo_mecha_v2
from estrategias_contexto_fresco import rechazo_zona


def _candle_close(rows):
    ordered = sorted(rows, key=lambda r: r["quality"]["event_ns_candidate"])
    return {
        "from": int(ordered[-1]["payload"]["candles"]["1"]["from"]),
        "end": int(ordered[-1]["payload"]["candles"]["1"]["to"]),
        "open": float(ordered[0]["payload"]["candles"]["1"]["open"]),
        "high": max(float(r["payload"]["candles"]["1"]["max"]) for r in ordered),
        "low": min(float(r["payload"]["candles"]["1"]["min"]) for r in ordered),
        "close": float(ordered[-1]["payload"]["value"]),
    }


def construir_velas(path):
    path = __import__("pathlib").Path(path)
    m = verify(path)
    grupos = defaultdict(lambda: defaultdict(list))
    for segment in m["segments"]:
        with open_segment(path / segment["file"], "rt") as handle:
            for line in handle:
                row = json.loads(line)
                if row["channel"] != "candles-generated":
                    continue
                candle = row["payload"].get("candles", {}).get("1")
                ns = row["quality"]["event_ns_candidate"]
                if not isinstance(candle, dict) or ns is None:
                    continue
                start = candle.get("from")
                if type(start) is not int:
                    continue
                grupos[row["asset"]][start].append(row)
    velas = {}
    for asset, minutos in grupos.items():
        velas[asset] = [
            _candle_close(minutos[start])
            for start in sorted(minutos)
        ]
    return m, velas


def resumen(counter):
    win = counter["WIN"]
    loss = counter["LOSS"]
    flat = counter["FLAT"]
    binary = win + loss
    return {
        "WIN": win,
        "LOSS": loss,
        "FLAT": flat,
        "WR": round(100 * win / binary, 2) if binary else None,
        "PNL83": round(.83 * win - loss, 2),
        "PNL75": round(.75 * win - loss, 2),
    }


def reconciliar(path):
    m, velas = construir_velas(path)
    totals = defaultdict(Counter)
    for asset, bars in velas.items():
        for i in range(24, len(bars)):
            current = bars[i-24:i]
            outcome = bars[i]
            if any(b["from"] - a["from"] != 60
                   for a, b in zip(current, current[1:] + [outcome])):
                continue
            regime = diagnosticar_contexto(current)["estado"]
            if regime in ("SUCIO", "CAOTICO"):
                continue
            detectors = (
                ("BASE", rechazo_zona(current, regime)),
                ("MECHA_V1", rechazo_mecha(current)),
                ("MECHA_V2", rechazo_mecha_v2(current)),
            )
            delta = outcome["close"] - outcome["open"]
            for name, result in detectors:
                direction = result["direccion"]
                if not direction:
                    continue
                result_name = (
                    "FLAT" if delta == 0
                    else "WIN" if (delta > 0) == (direction == "call")
                    else "LOSS"
                )
                totals[name][result_name] += 1
                totals[name + ":" + direction][result_name] += 1
                totals[name + ":" + asset][result_name] += 1
    return {
        "session": m["session"],
        "capture_state": m["capture_state"],
        "authorizes_trades": m["authorizes_trades"],
        "authorizes_learning": m["authorizes_learning"],
        "limitations": [
            "Intravel candle close reconstructed from observed value, not broker settlement",
            "No fills, payouts, commissions or binary outcome certificates",
            "Only evidence within the capture is reconciled",
        ],
        "totals": {
            name: resumen(totals[name])
            for name in ("BASE", "MECHA_V1", "MECHA_V2")
        },
        "directions": {
            name: resumen(totals[name])
            for name in (
                "BASE:call", "BASE:put",
                "MECHA_V1:call", "MECHA_V1:put",
                "MECHA_V2:call", "MECHA_V2:put",
            )
        },
        "assets": {
            name: resumen(totals[name])
            for name in totals
            if name.count(":") == 1 and not name.endswith(("call", "put"))
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session")
    args = parser.parse_args()
    print(json.dumps(reconciliar(args.session), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
