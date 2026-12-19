"""Development-only comparison of existing detectors using causal observed quotes.

No orders, learning, broker outcomes, or changes to the operational bot.
Fixed windows: 181 for CHOCH/EMA historical comparators, 24 for retest and
trend continuation; BASE is repeated on each matched universe.
"""
import argparse
import hashlib
import json
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime, timezone

from almacenar_intravela_v2 import verify, open_segment
from auditar_minutos_intravela_v3 import reconstruir
from auditar_procesamiento_intravela_v2 import summarize
from contexto_mercado_fresco import diagnosticar_contexto
from reconciliar_resultados_intravela_v2 import (
    REPLAY_FIELDS, REPLAY_BUDGETS_MS, replay_context, later_reference,
    development_label,
)
from estrategias_contexto_fresco import rechazo_zona, ruptura_retest, continuacion_tendencia
from estrategia_choch_estructural_v1 import detectar_cambio_estructura_choch, choch_estructural
from estrategia_pullback_ema_estructural_v1 import ema_causal, pullback_ema_estructural
from estrategia_pullback_ema_estructural_v2 import pullback_ema_v2
from zonas import entrada_pullback
from price_action import patron_price_action_avanzado, rechazo_real
from indicadores import volatilidad

FAMILIES = {
    24: ("BASE", "RUPTURA_RETEST", "CONTINUACION_TENDENCIA"),
    181: ("BASE", "CHOCH_BASE", "CHOCH_ESTRUCTURAL_V1",
          "EMA_BASE", "EMA_ESTRUCTURAL_V1", "EMA_ESTRUCTURAL_V2"),
}
LABELS = ("DIRECTIONAL_MATCH", "DIRECTIONAL_MISMATCH", "FLAT", "UNVERIFIED")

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

def detect(history, regime, size):
    yield "BASE", rechazo_zona(history, regime)["direccion"]
    if size == 24:
        yield "RUPTURA_RETEST", ruptura_retest(history, regime)["direccion"]
        yield "CONTINUACION_TENDENCIA", continuacion_tendencia(history, regime)["direccion"]
        return
    h,l,c,o = ([b[k] for b in history] for k in ("high","low","close","open"))
    direction, _ = detectar_cambio_estructura_choch(h,l,c,o)
    yield "CHOCH_BASE", {1:"call",-1:"put"}.get(direction)
    yield "CHOCH_ESTRUCTURAL_V1", choch_estructural(history)["direccion"]
    p,_,_ = patron_price_action_avanzado(o,c,h,l)
    rr,_ = rechazo_real(o,c,h,l)
    vol = volatilidad(h,l,14)
    e = ema_causal(c,21)
    dirs = [d for d in ("call","put") if vol>0 and entrada_pullback(d,c[-1],e,None,None,vol,p,rr)]
    for d in dirs or [None]:
        yield "EMA_BASE", d
    yield "EMA_ESTRUCTURAL_V1", pullback_ema_estructural(history)["direccion"]
    yield "EMA_ESTRUCTURAL_V2", pullback_ema_v2(history)["direccion"]

def checked_manifest(path, expected_sha):
    raw = (path / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("DEVELOPMENT_MANIFEST_HASH_MISMATCH")
    m = json.loads(raw)
    if (m.get("status") != "DEVELOPMENT_ONLY"
            or m.get("capture_state") != "COMPLETE"
            or m.get("authorizes_trades") is not False
            or m.get("authorizes_learning") is not False
            or m.get("evaluation_sealed") is not True
            or not isinstance(m.get("session"), str) or not m["session"]):
        raise ValueError("UNSAFE_CAPTURE")
    return m

def utc_day(minute):
    return datetime.fromtimestamp(minute, timezone.utc).date().isoformat()

def compare(path, expected_sha):
    manifest_path = path / "manifest.json"
    m = checked_manifest(path, expected_sha)
    if verify(path) != m:
        raise ValueError("DEVELOPMENT_MANIFEST_CHANGED")
    rows = []
    for segment in m["segments"]:
        with open_segment(path / segment["file"], "rt") as handle:
            rows.extend(json.loads(line) for line in handle)
    if not rows or summarize(rows, high_resolution=True)["total"]["missing_processing"]:
        raise ValueError("REPLAY_REQUIRES_HIGH_RESOLUTION")
    for values, strict in (([r["sequence"] for r in rows], True),
                           ([r["processing_perf"]["received_ns"] for r in rows],False),
                           ([r["processing_perf"]["normalized_ns"] for r in rows],False)):
        if any(b<a or (strict and b==a) for a,b in zip(values,values[1:])):
            raise ValueError("INVALID_REPLAY_ORDER")
    by_seq = {r["sequence"]:r for r in rows}
    groups = defaultdict(list)
    for r in rows:
        if r["channel"] == "candles-generated":
            groups[r["asset"]].append(r)
    events = [r["quality"]["event_ns_candidate"] for r in rows
              if r["channel"] == "candles-generated"
              and type(r["quality"]["event_ns_candidate"]) is int]
    if not events or min(events) <= 0:
        raise ValueError("NO_MARKET_EVENT_SPAN")
    market_event_span_ns = [min(events), max(events)]
    del events
    bars_by_asset = reconstruir(rows, quote_metadata=True)
    output = {}
    for size, names in FAMILIES.items():
        coverage = Counter()
        regimes = Counter()
        by_asset = defaultdict(Counter)
        by_day = defaultdict(Counter)
        counts = {name:{str(b):Counter() for b in REPLAY_BUDGETS_MS} for name in names}
        signals = []
        for asset,bars in sorted(bars_by_asset.items()):
            obs = groups[asset]
            ctx = PrefixContext(obs)
            ticks = [r["processing_perf"]["received_ns"] for r in obs]
            for i in range(size,len(bars)):
                history,target = bars[i-size:i],bars[i]
                if any(b["from"]-a["from"] != 60 for a,b in zip(history,history[1:]+[target])):
                    continue
                coverage["windows"] += 1
                day = utc_day(target["from"])
                by_day[day]["windows"] += 1
                entry = target.get("entry_observation")
                if not entry:
                    coverage["missing_entry"] += 1
                    continue
                row = by_seq[entry["sequence"]]
                seq = row["sequence"]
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
                by_day[day]["evaluated"] += 1
                by_asset[asset]["evaluated"] += 1
                for name,direction in detect(causal,regime,size):
                    if direction is None:
                        continue
                    if direction not in ("call","put"):
                        raise ValueError("DIRECTION_INVALID")
                    labels={}
                    for budget in REPLAY_BUDGETS_MS:
                        ref=later_reference(obs,ticks,row,target["from"],perf["normalized_ns"]+budget*10**6)
                        label=development_label(ref,target,by_seq,asset,direction)
                        labels[str(budget)]=label
                        counts[name][str(budget)][label]+=1
                    signals.append(dict(detector=name,asset=asset,entry_sequence=seq,minute=target["from"],
                                        direction=direction,regime=regime,labels=labels))
                    by_asset[asset][name]+=1
        output[str(size)] = dict(coverage=dict(coverage),regimes=dict(regimes),
            by_asset={a:dict(c) for a,c in by_asset.items()},
            by_utc_day={d:dict(c) for d,c in sorted(by_day.items())},
            detectors={n:{b:dict(candidates=sum(c.values()),**{k:c[k] for k in LABELS})
                          for b,c in budgets.items()} for n,budgets in counts.items()},
            signals=signals,unique_entry_sequences=len({s["entry_sequence"] for s in signals}))
    if hashlib.sha256(manifest_path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError("DEVELOPMENT_MANIFEST_CHANGED")
    return dict(session=m["session"],manifest_sha256=expected_sha,
                market_event_span_ns=market_event_span_ns,
                status="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,windows=output)

def compare_batch(plan_path):
    """Explicitly authorized development manifests only; never discover captures."""
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if (not isinstance(plan, dict) or plan.get("purpose") != "DEVELOPMENT_ONLY"
            or not isinstance(plan.get("sessions"), list) or not plan["sessions"]):
        raise ValueError("INVALID_DEVELOPMENT_BATCH_PLAN")
    admitted = []
    identities, hashes = set(), set()
    for item in plan["sessions"]:
        if (not isinstance(item, dict) or set(item) != {"path","manifest_sha256"}
                or not isinstance(item["path"], str)
                or not isinstance(item["manifest_sha256"], str)):
            raise ValueError("INVALID_DEVELOPMENT_BATCH_ENTRY")
        path = (plan_path.parent / item["path"]).resolve()
        sha = item["manifest_sha256"]
        m = checked_manifest(path, sha)
        if m["session"] in identities or sha in hashes:
            raise ValueError("DUPLICATE_DEVELOPMENT_SESSION")
        identities.add(m["session"])
        hashes.add(sha)
        admitted.append((path,sha))
    # Each session has its own complete prefix and warmup; never concatenate.
    reports = [compare(path,sha) for path,sha in admitted]
    reports.sort(key=lambda r:r["market_event_span_ns"][0])
    for prev,cur in zip(reports,reports[1:]):
        if cur["market_event_span_ns"][0]//(60*10**9) <= prev["market_event_span_ns"][1]//(60*10**9):
            raise ValueError("OVERLAPPING_DEVELOPMENT_SESSIONS")

    output = {}
    for size,names in FAMILIES.items():
        coverage, regimes = Counter(), Counter()
        by_day = defaultdict(Counter)
        by_asset = defaultdict(Counter)
        totals = {n:{str(b):Counter() for b in REPLAY_BUDGETS_MS} for n in names}
        day_labels = defaultdict(lambda:{n:{str(b):Counter() for b in REPLAY_BUDGETS_MS} for n in names})
        unique_minutes, unique_asset_minutes = set(), set()
        total_sequences = 0
        for report in reports:
            w = report["windows"][str(size)]
            coverage.update(w["coverage"])
            regimes.update(w["regimes"])
            for a,c in w["by_asset"].items():
                by_asset[a].update(c)
            for d,c in w["by_utc_day"].items():
                by_day[d].update(c)
            for n,budgets in w["detectors"].items():
                for b,c in budgets.items():
                    totals[n][b].update(c)
            total_sequences += w["unique_entry_sequences"]
            for signal in w["signals"]:
                day = utc_day(signal["minute"])
                unique_minutes.add(signal["minute"])
                unique_asset_minutes.add((signal["asset"],signal["minute"]))
                for b,label in signal["labels"].items():
                    day_labels[day][signal["detector"]][b][label] += 1
        # Include every day with eligible windows, even if no detector emitted.
        daily = {}
        for d,c in sorted(by_day.items()):
            daily[d] = dict(coverage=dict(c),detectors={
                n:{b:dict(candidates=sum(v.values()),**{k:v[k] for k in LABELS})
                   for b,v in counts.items()} for n,counts in day_labels[d].items()})
        output[str(size)] = dict(coverage=dict(coverage),regimes=dict(regimes),
            by_asset={a:dict(c) for a,c in sorted(by_asset.items())},
            detectors={n:{b:{k:c[k] for k in ("candidates",*LABELS)}
                       for b,c in budgets.items()} for n,budgets in totals.items()},
            by_utc_day=daily,eligible_utc_days=sum(c["evaluated"]>0 for c in by_day.values()),
            unique_session_entry_sequences=total_sequences,
            unique_signal_minutes=len(unique_minutes),
            unique_signal_asset_minutes=len(unique_asset_minutes))
    return dict(status="DEVELOPMENT_BATCH_DIRECTIONAL_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,
                sessions=reports,windows=output,
                limitations=["Sessions are not joined; context resets per session",
                             "Overlapping detector signals and assets are not independent outcomes",
                             "Observed directional comparisons only; not broker outcomes or independent validation"])

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session",type=Path,nargs="?")
    parser.add_argument("--development-sha")
    parser.add_argument("--batch-plan",type=Path)
    args=parser.parse_args()
    if args.batch_plan:
        if args.session is not None or args.development_sha is not None:
            parser.error("--batch-plan cannot be combined with a single session")
        result=compare_batch(args.batch_plan)
    else:
        if args.session is None or args.development_sha is None:
            parser.error("session and --development-sha required")
        result=compare(args.session,args.development_sha)
    print(json.dumps(result,indent=2))
