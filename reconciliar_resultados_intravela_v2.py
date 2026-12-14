"""Offline reconciliation of captured intravela candles with later intravela closes.

Development-only. It uses no broker settlement, payout, fill or order result.
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from auditar_minutos_intravela_v3 import reconstruir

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
    path = Path(path)
    m = verify(path)
    if m.get("capture_state")!="COMPLETE" or m.get("authorizes_trades") is not False or m.get("authorizes_learning") is not False:
        raise ValueError("UNSAFE_CAPTURE")
    def rows():
        for segment in m["segments"]:
            with open_segment(path / segment["file"], "rt") as handle:
                for line in handle:
                    yield json.loads(line)
    return m, reconstruir(rows(), receipt_metadata=True)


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


def receipt_order(current, outcome):
    ready = [b.get("receipt_ready") for b in current]
    first = outcome.get("first_second_observed")
    def valid(key):
        return (isinstance(key, (tuple, list)) and len(key)==2
                and type(key[0]) is int and key[0]>=0
                and type(key[1]) is int and key[1]>0)
    if not ready or not all(valid(k) for k in ready) or not valid(first):
        return "missing_receipt"
    latest = max(tuple(k) for k in ready)
    first = tuple(first)
    if latest >= first or latest[1] >= first[1]:
        return "history_not_before_first_observation"
    return "history_before_first_observation"


def reconciliar(path):
    m, velas = construir_velas(path)
    totals = defaultdict(Counter)
    coverage = Counter()
    regimes = Counter()
    receipt_diagnostics = Counter()
    for asset, bars in velas.items():
        for i in range(24, len(bars)):
            current = bars[i-24:i]
            outcome = bars[i]
            if any(b["from"] - a["from"] != 60
                   for a, b in zip(current, current[1:] + [outcome])):
                continue
            coverage["contiguous_windows"] += 1
            receipt_diagnostics[receipt_order(current, outcome)] += 1
            regime = diagnosticar_contexto(current)["estado"]
            regimes[regime] += 1
            if regime in ("SUCIO", "CAOTICO"):
                coverage["blocked_regime"] += 1
                continue
            # M1 reconstruction is retrospective; availability at outcome open is not certified.
            coverage["blocked_causal_unverified"] += 1
            continue
    return {
        "session": m["session"],
        "capture_state": m["capture_state"],
        "authorizes_trades": m["authorizes_trades"],
        "authorizes_learning": m["authorizes_learning"],
        "evaluation_status": "BLOCKED_CAUSAL_UNVERIFIED",
        "coverage": {k: coverage[k] for k in ("contiguous_windows", "blocked_regime", "blocked_causal_unverified")},
        "regimes": dict(regimes),
        "receipt_diagnostics": {k: receipt_diagnostics[k] for k in ("missing_receipt", "history_not_before_first_observation", "history_before_first_observation")},
        "limitations": [
            "Intravel candle close reconstructed from observed value, not broker settlement",
            "No fills, payouts, commissions or binary outcome certificates",
            "Only evidence within the capture is reconciled",
            "No detector scoring until history availability and entry reference are verified",
            "Receipt order is diagnostic only; first observed update does not certify an entry at minute open",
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
