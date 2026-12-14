"""Offline reconciliation of captured intravela candles with later intravela closes.

Development-only. It uses no broker settlement, payout, fill or order result.
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from math import isfinite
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
    return m, reconstruir(rows(), quote_metadata=True)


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


def quote_diagnostics(current, outcome):
    if receipt_order(current, outcome)!="history_before_first_observation":
        return "history_unverified", None
    entry=outcome.get("entry_observation")
    close=outcome.get("close_observation")
    def valid(q):
        return (isinstance(q,dict) and all(type(q.get(k)) is int and q[k]>=0
                for k in ("event_ns","monotonic_ns","sequence","receive_ns"))
                and q["sequence"]>0 and type(q.get("value")) in (int,float)
                and isfinite(q["value"]))
    if not valid(entry) or not valid(close):
        return "missing_quote", None
    ek=(entry["monotonic_ns"],entry["sequence"])
    ck=(close["monotonic_ns"],close["sequence"])
    start=outcome["from"]*10**9
    end=outcome["end"]*10**9
    if (ek!=tuple(outcome["first_second_observed"])
        or not start<=entry["event_ns"]<start+2*10**9
        or not end<=close["event_ns"]<end+10**9
        or ek>=ck or entry["sequence"]>=close["sequence"]
        or entry["event_ns"]>=close["event_ns"]
        or close["value"]!=outcome["close"]):
        return "invalid_quote_order", None
    historical=outcome["open"]
    observed=entry["value"]
    return "observed_reference_only", dict(
        opening_matches=historical==observed,
        direction_changed=((close["value"]>historical)-(close["value"]<historical)
                           !=(close["value"]>observed)-(close["value"]<observed)),
        event_offset_ns=entry["event_ns"]-start)


def reconciliar(path, *, observed_proxy=False):
    m, velas = construir_velas(path)
    totals = defaultdict(Counter)
    coverage = Counter()
    regimes = Counter()
    receipt_diagnostics = Counter()
    quote_counts = Counter()
    quote_offsets = []
    reasons = defaultdict(Counter)
    evaluated = Counter()
    for asset, bars in velas.items():
        for i in range(24, len(bars)):
            current = bars[i-24:i]
            outcome = bars[i]
            if any(b["from"] - a["from"] != 60
                   for a, b in zip(current, current[1:] + [outcome])):
                continue
            coverage["contiguous_windows"] += 1
            receipt_diagnostics[receipt_order(current, outcome)] += 1
            status, detail = quote_diagnostics(current, outcome)
            quote_counts[status] += 1
            if detail is not None:
                quote_counts["opening_matches" if detail["opening_matches"] else "opening_differs"] += 1
                quote_counts["direction_changed"] += int(detail["direction_changed"])
                quote_offsets.append(detail["event_offset_ns"])
            regime = diagnosticar_contexto(current)["estado"]
            regimes[regime] += 1
            if regime in ("SUCIO", "CAOTICO"):
                coverage["blocked_regime"] += 1
                continue
            if not observed_proxy or status!="observed_reference_only":
                coverage["blocked_causal_unverified"] += 1
                continue
            coverage["proxy_windows"] += 1
            history=[{k:b[k] for k in ("from","end","open","high","low","close")} for b in current]
            detectors=(("BASE",rechazo_zona(history,regime)),
                       ("MECHA_V1",rechazo_mecha(history)),
                       ("MECHA_V2",rechazo_mecha_v2(history)))
            delta=outcome["close_observation"]["value"]-outcome["entry_observation"]["value"]
            for name,result in detectors:
                evaluated[name]+=1
                reasons[name][result["razon"]]+=1
                direction=result["direccion"]
                if direction is None:
                    reasons[name]["NO_SIGNAL"]+=1
                    continue
                if direction not in ("call","put") or result.get("operable") is not False:
                    raise ValueError("UNEXPECTED_DETECTOR_OUTPUT")
                label="FLAT" if delta==0 else "WIN" if (delta>0)==(direction=="call") else "LOSS"
                for key in (name,name+":"+direction,name+":"+asset):
                    totals[key][label]+=1
    return {
        "session": m["session"],
        "capture_state": m["capture_state"],
        "authorizes_trades": m["authorizes_trades"],
        "authorizes_learning": m["authorizes_learning"],
        "evaluation_status": "OBSERVED_DIRECTIONAL_PROXY_ONLY" if observed_proxy else "BLOCKED_CAUSAL_UNVERIFIED",
        "proxy_windows": coverage["proxy_windows"],
        "detector_diagnostics": {n: {"evaluated": evaluated[n], "signals": sum(totals[n].values()), "no_signal": reasons[n]["NO_SIGNAL"], "reasons": {k:v for k,v in reasons[n].items() if k!="NO_SIGNAL"}} for n in ("BASE","MECHA_V1","MECHA_V2")},
        "coverage": {k: coverage[k] for k in ("contiguous_windows", "blocked_regime", "blocked_causal_unverified")},
        "regimes": dict(regimes),
        "quote_diagnostics": {k: quote_counts[k] for k in ("history_unverified", "missing_quote", "invalid_quote_order", "observed_reference_only", "opening_matches", "opening_differs", "direction_changed")},
        "entry_event_offset_ns": {"min": min(quote_offsets), "max": max(quote_offsets)} if quote_offsets else None,
        "receipt_diagnostics": {k: receipt_diagnostics[k] for k in ("missing_receipt", "history_not_before_first_observation", "history_before_first_observation")},
        "limitations": [
            "Intravel candle close reconstructed from observed value, not broker settlement",
            "No fills, payouts, commissions or binary outcome certificates",
            "Only evidence within the capture is reconciled",
            "Default scoring remains sealed; explicit proxy uses observed quotes only",
            "Proxy assumes instantaneous detector computation; retrospective selection and overlapping windows limit inference",
            "WIN LOSS WR and PNL fields are directional labels and hypothetical arithmetic, not broker results",
            "Receipt order is diagnostic only; first observed update does not certify an entry at minute open",
            "Quote comparison is descriptive only; no execution latency or settlement verified",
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
    parser.add_argument("--observed-proxy", action="store_true", help="Offline directional research only; no execution certification")
    args = parser.parse_args()
    print(json.dumps(reconciliar(args.session, observed_proxy=args.observed_proxy), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
