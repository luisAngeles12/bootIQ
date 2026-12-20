"""Offline reconciliation of captured intravela candles with later intravela closes.

Development-only. It uses no broker settlement, payout, fill or order result.
"""
import argparse
from bisect import bisect_left, bisect_right
from auditar_procesamiento_intravela_v2 import summarize
from ventanas_calidad_intravela_v2 import Windows, WINDOWS
import json
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
from math import isfinite
from auditar_minutos_intravela_v3 import reconstruir

from almacenar_intravela_v2 import verify, open_segment
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_rechazo_mecha_v1 import rechazo_mecha
from estrategia_rechazo_mecha_v2 import rechazo_mecha_v2
from estrategia_rechazo_mecha_v3 import rechazo_mecha_v3
from estrategia_rechazo_mecha_v4 import rechazo_mecha_v4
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



# Fixed experimental total budgets after first-quote normalization, not latency estimates.
REPLAY_BUDGETS_MS = (0, 5, 20, 100)
REPLAY_FIELDS = ("from", "end", "open", "high", "low", "close")


def replay_context(observations, history, sequence, cutoff):
    prefix = [r for r in observations if r["sequence"] < sequence
              and r["processing_perf"]["normalized_ns"] < cutoff]
    asset = observations[0]["asset"] if observations else None
    available = {b["from"]: b for b in reconstruir(prefix).get(asset, [])}
    if not all(b["from"] in available for b in history):
        return "CONTEXT_INCOMPLETE", None
    causal = [{k: available[b["from"]][k] for k in REPLAY_FIELDS} for b in history]
    reference = [{k: b[k] for k in REPLAY_FIELDS} for b in history]
    if causal != reference:
        return "CONTEXT_DIFFERENT", None
    return "CONTEXT_IDENTICAL", causal


class PrefixContext:
    """Exact full-history shortcut if every relevant raw observation is already
    included in the prefix and the prefix bounds span the history.
    Otherwise call the original unrestricted causal reconstruction.
    """
    def __init__(self, observations):
        self.rows = observations
        self.seqs, self.norms, self.low, self.high = [], [], [], []
        self.last = {}
        lo = hi = None
        for row in observations:
            seq = row["sequence"]
            norm = row["processing_perf"]["normalized_ns"]
            self.seqs.append(seq)
            self.norms.append(norm)
            ns = row["quality"]["event_ns_candidate"]
            c = row["payload"].get("candles", {}).get("1")
            if type(ns) is int and isinstance(c, dict):
                t = c.get("from")
                if type(t) is int and c.get("to") == t+1 and t*10**9 <= ns < (t+2)*10**9:
                    self.last[t//60*60] = (seq, norm)
                    lo = ns if lo is None else min(lo, ns)
                    hi = ns if hi is None else max(hi, ns)
            self.low.append(lo)
            self.high.append(hi)

    def context(self, history, seq, cutoff):
        n = min(bisect_left(self.seqs, seq), bisect_left(self.norms, cutoff))
        if (n and self.low[n-1] is not None
                and self.low[n-1] <= history[0]["from"]*10**9
                and self.high[n-1] >= history[-1]["end"]*10**9
                and all(b["from"] in self.last
                        and self.last[b["from"]][0] < seq
                        and self.last[b["from"]][1] < cutoff for b in history)):
            return "CONTEXT_IDENTICAL", [{k:b[k] for k in REPLAY_FIELDS} for b in history]
        return replay_context(self.rows, history, seq, cutoff)

def later_reference(observations, received, entry_row, minute, deadline):
    # Do not search past an invalid first post-deadline observation.
    idx = bisect_right(received, deadline)
    if idx == len(observations):
        return {"status": "NO_LATER_QUOTE"}
    row = observations[idx]
    q = row["quality"]
    e = q["event_ns_candidate"]
    c = row["payload"].get("candles", {}).get("1")
    t = c.get("from") if isinstance(c, dict) else None
    v = row["payload"].get("value")
    if (row["sequence"] <= entry_row["sequence"]
        or row["asset"] != entry_row["asset"]
        or q.get("out_of_order") or q.get("duplicate_in_cache")
        or type(e) is not int or e < entry_row["quality"]["event_ns_candidate"]
        or type(t) is not int or c.get("to") != t+1
        or not minute <= t < minute+60
        or not t*10**9 <= e < (t+2)*10**9
        or not minute*10**9 <= e < (minute+60)*10**9
        or type(v) not in (float, int) or not isfinite(v)):
        return {"status": "QUOTE_UNVERIFIED"}
    return dict(status="OBSERVED_REFERENCE_ONLY", sequence=row["sequence"],
                value=v, event_offset_ns=e-minute*10**9,
                receipt_after_deadline_ns=received[idx]-deadline)


def signal_quality(rows, signals):
    """Receipt-time annotations only; never filter a detector candidate."""
    by_sequence = defaultdict(list)
    for signal in signals:
        by_sequence[signal["entry_sequence"]].append(signal)
    engine = Windows()
    totals = {str(w): Counter() for w in WINDOWS}
    by_detector = {}
    found = set()
    for row in rows:
        result = engine.add(row)
        matches = by_sequence.get(result["sequence"], ())
        if not matches:
            continue
        found.add(result["sequence"])
        for signal in matches:
            if signal["asset"] != result["stream"]:
                raise ValueError("SIGNAL_QUALITY_STREAM_MISMATCH")
            signal["receipt_quality_windows"] = dict(result["windows"])
            counts = by_detector.setdefault(signal["detector"],
                {str(w): Counter() for w in WINDOWS})
            for window, status in result["windows"].items():
                totals[window][status] += 1
                counts[window][status] += 1
    if found != set(by_sequence):
        raise ValueError("SIGNAL_QUALITY_SEQUENCE_MISSING")
    return dict(policy="RECEIPT_TIME_DIAGNOSTIC_ONLY", candidates=len(signals),
                unique_entry_sequences=len(found),
                windows={w: dict(c) for w,c in totals.items()},
                by_detector={name: {w: dict(c) for w,c in counts.items()}
                             for name,counts in sorted(by_detector.items())})


def development_label(reference, target, by_seq, asset, direction):
    """Compare observed quotes only, never an order or settlement."""
    if reference.get("status")!="OBSERVED_REFERENCE_ONLY":
        return "UNVERIFIED"
    close = target.get("close_observation")
    if not isinstance(close,dict):
        return "UNVERIFIED"
    entry_row = by_seq.get(reference.get("sequence"))
    close_row = by_seq.get(close.get("sequence"))
    if not entry_row or not close_row or direction not in ("call","put"):
        return "UNVERIFIED"
    if entry_row["asset"]!=asset or close_row["asset"]!=asset:
        return "UNVERIFIED"
    eq,cq=entry_row["quality"],close_row["quality"]
    e,c=eq["event_ns_candidate"],cq["event_ns_candidate"]
    end=target["end"]*10**9
    candle=close_row["payload"].get("candles",{}).get("1",{})
    first,last=reference.get("value"),close.get("value")
    if (any(q.get("out_of_order") or q.get("duplicate_in_cache") for q in (eq,cq))
        or type(e) is not int or type(c) is not int
        or not target["from"]*10**9<=e<end<=c<end+10**9
        or entry_row["sequence"]>=close_row["sequence"]
        or entry_row["processing_perf"]["received_ns"]>=close_row["processing_perf"]["received_ns"]
        or candle.get("from")!=target["end"]-1 or candle.get("to")!=target["end"]
        or any(type(v) not in (int,float) or not isfinite(v) for v in (first,last))
        or entry_row["payload"]["value"]!=first or close_row["payload"]["value"]!=last
        or close.get("event_ns")!=c or target["close"]!=last):
        return "UNVERIFIED"
    if last==first:
        return "FLAT"
    return "DIRECTIONAL_MATCH" if (last>first)==(direction=="call") else "DIRECTIONAL_MISMATCH"


def replay_diagnostics(rows, *, development_study=False, extended_mecha_family=False):
    rows = list(rows)
    # Legacy or partially instrumented sessions are not eligible.
    processing = summarize(rows, high_resolution=True)["total"]
    if not rows or processing["missing_processing"]:
        raise ValueError("REPLAY_REQUIRES_HIGH_RESOLUTION")
    seqs = [r["sequence"] for r in rows]
    received = [r["processing_perf"]["received_ns"] for r in rows]
    normalized = [r["processing_perf"]["normalized_ns"] for r in rows]
    if (any(b <= a for a,b in zip(seqs,seqs[1:]))
        or any(b < a for a,b in zip(received,received[1:]))
        or any(b < a for a,b in zip(normalized,normalized[1:]))):
        raise ValueError("INVALID_REPLAY_ORDER")
    by_seq = {r["sequence"]:r for r in rows}
    groups = defaultdict(list)
    for r in rows:
        if r["channel"] == "candles-generated":
            groups[r["asset"]].append(r)
    coverage, regimes = Counter(), Counter()
    detector_names = ("BASE","MECHA_V1","MECHA_V2")
    if extended_mecha_family:
        detector_names += ("MECHA_V3","MECHA_V4")
    diagnostics = {n:Counter() for n in detector_names}
    reasons = {n:{"candidate":Counter(),"no_signal":Counter()} for n in diagnostics}
    by_regime = defaultdict(lambda: {n:Counter() for n in diagnostics})
    v2_retention = Counter()
    v2_rejections_given_v1 = Counter()
    signals = []
    study = {n:{str(b):Counter() for b in REPLAY_BUDGETS_MS} for n in diagnostics}
    for asset,bars in sorted(reconstruir(rows, quote_metadata=True).items()):
        observations = groups[asset]
        ticks = [r["processing_perf"]["received_ns"] for r in observations]
        ctx = PrefixContext(observations)
        for i in range(24,len(bars)):
            history, target = bars[i-24:i], bars[i]
            if any(b["from"]-a["from"] != 60 for a,b in zip(history,history[1:]+[target])):
                continue
            coverage["windows"] += 1
            entry = target.get("entry_observation")
            if not entry:
                coverage["missing_entry"] += 1
                continue
            seq = entry["sequence"]
            row = by_seq[seq]
            perf = row["processing_perf"]
            status,_ = ctx.context(history,seq,perf["received_ns"])
            coverage["receipt_"+status] += 1
            status,causal = ctx.context(history,seq,perf["normalized_ns"])
            coverage["normalized_"+status] += 1
            if causal is None:
                continue
            regime = diagnosticar_contexto(causal)["estado"]
            regimes[regime] += 1
            if regime in ("SUCIO","CAOTICO"):
                coverage["blocked_regime"] += 1
                continue
            coverage["evaluated"] += 1
            results = (("BASE",rechazo_zona(causal,regime)),
                       ("MECHA_V1",rechazo_mecha(causal)),
                       ("MECHA_V2",rechazo_mecha_v2(causal)))
            if extended_mecha_family:
                results += (("MECHA_V3",rechazo_mecha_v3(causal)),
                            ("MECHA_V4",rechazo_mecha_v4(causal)))
            for name,result in results:
                direction = result["direccion"]
                reason = result.get("razon")
                if (direction not in (None,"call","put") or result.get("operable") is not False
                    or not isinstance(reason,str) or not reason):
                    raise ValueError("UNEXPECTED_DETECTOR_OUTPUT")
                diagnostics[name][direction or "NO_SIGNAL"] += 1
                by_regime[regime][name][direction or "NO_SIGNAL"] += 1
                reasons[name]["candidate" if direction else "no_signal"][reason] += 1
            v1,v2 = results[1][1],results[2][1]
            if v1["direccion"] is not None:
                v2_retention["v1_candidates"] += 1
                if v2["direccion"] is None:
                    v2_retention["v2_no_signal"] += 1
                    v2_rejections_given_v1[v2["razon"]] += 1
                elif v2["direccion"] == v1["direccion"]:
                    v2_retention["v2_same_direction"] += 1
                else:
                    v2_retention["v2_different_direction"] += 1
            elif v2["direccion"] is not None:
                v2_retention["v2_without_v1"] += 1
            for name,result in results:
                direction = result["direccion"]
                if direction is None:
                    continue
                refs = {str(b):later_reference(observations,ticks,row,target["from"],
                        perf["normalized_ns"]+b*10**6) for b in REPLAY_BUDGETS_MS}
                signal = dict(asset=asset,minute=target["from"],detector=name,
                    direction=direction,entry_sequence=seq,entry_reference=entry["value"],
                    regime=regime,reason=result["razon"],references=refs)
                if development_study:
                    labels = {b:development_label(ref,target,by_seq,asset,direction)
                              for b,ref in refs.items()}
                    signal["development_directional_labels"] = labels
                    for b,label in labels.items():
                        study[name][b][label] += 1
                signals.append(signal)
    report = dict(coverage=dict(coverage),regimes=dict(regimes),
                detector_diagnostics={k:dict(v) for k,v in diagnostics.items()},
                budgets_ms=list(REPLAY_BUDGETS_MS),signals=signals,
                signal_quality=signal_quality(rows, signals),
                detector_reason_diagnostics={
                    "policy":"DIAGNOSTIC_ONLY_NO_THRESHOLD_CHANGES",
                    "by_detector":{n:{k:dict(c) for k,c in groups.items()}
                                   for n,groups in reasons.items()},
                    "by_regime":{reg:{n:dict(c) for n,c in groups.items()}
                                 for reg,groups in sorted(by_regime.items())},
                    "v2_given_v1":{k:v2_retention[k] for k in ("v1_candidates",
                        "v2_no_signal","v2_same_direction","v2_different_direction","v2_without_v1")},
                    "v2_rejection_reasons_given_v1":dict(v2_rejections_given_v1)})
    if extended_mecha_family:
        report["comparison_family"] = "EXPLICIT_MECHA_V1_TO_V4_PLUS_BASE"
    if development_study:
        report["development_study"] = dict(
            policy="OBSERVED_DIRECTION_ONLY_NOT_BROKER_OUTCOME",
            detectors={n:{b:dict(candidates=sum(counts.values()),
                **{k:counts[k] for k in ("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")})
                for b,counts in budgets.items()} for n,budgets in study.items()})
    return report


def causal_replay(path, *, development_sha=None, extended_mecha_family=False):
    path = Path(path)
    if development_sha is not None:
        if (not isinstance(development_sha,str) or len(development_sha)!=64
            or any(c not in "0123456789abcdef" for c in development_sha)):
            raise ValueError("INVALID_DEVELOPMENT_MANIFEST_HASH")
        if hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest()!=development_sha:
            raise ValueError("DEVELOPMENT_MANIFEST_HASH_MISMATCH")
    m = verify(path)
    if (m.get("capture_state") != "COMPLETE" or m.get("authorizes_trades") is not False
        or m.get("authorizes_learning") is not False or m.get("evaluation_sealed") is not True):
        raise ValueError("UNSAFE_CAPTURE")
    def rows():
        for segment in m["segments"]:
            with open_segment(path / segment["file"], "rt") as handle:
                for line in handle:
                    yield json.loads(line)
    report = replay_diagnostics(rows(),development_study=development_sha is not None,
                                extended_mecha_family=extended_mecha_family)
    if development_sha is not None and hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest()!=development_sha:
        raise ValueError("DEVELOPMENT_MANIFEST_CHANGED")
    return dict(session=m["session"],status="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY" if development_sha is not None else "CAUSAL_REPLAY_DIAGNOSTIC_ONLY",
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                **report,
                limitations=["Retrospective window selection; no independent evaluation",
                    "Prefix equality tests normalized records, not live decision availability",
                    "Fixed total budgets after normalization; zero is an optimistic bound",
                    "Signal quality is a receipt-time diagnostic, not a filter or proof of freshness",
                    ("Development observed directional comparisons only; no broker outcomes, payouts, fills or execution certification"
                     if development_sha is not None else
                     "References only; no outcomes, payouts, fills or execution certification")])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--causal-replay", action="store_true", help="Offline causal references only; no outcome scoring")
    mode.add_argument("--observed-proxy", action="store_true", help="Offline directional research only; no execution certification")
    mode.add_argument("--development-study", metavar="MANIFEST_SHA256", help="Explicit sealed development-only directional quote comparisons")
    parser.add_argument("--extended-mecha-family", action="store_true",
                        help="Include existing V3 and V4 only on the same causal 24-bar windows")
    args = parser.parse_args()
    if args.extended_mecha_family and not (args.causal_replay or args.development_study is not None):
        parser.error("--extended-mecha-family requires --causal-replay or --development-study")
    result = (causal_replay(args.session,development_sha=args.development_study,
                            extended_mecha_family=args.extended_mecha_family)
              if args.causal_replay or args.development_study is not None
              else reconciliar(args.session, observed_proxy=args.observed_proxy))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

