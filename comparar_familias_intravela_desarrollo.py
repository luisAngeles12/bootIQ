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

def compare(path, expected_sha):
    manifest_path = path / "manifest.json"
    if hashlib.sha256(manifest_path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError("DEVELOPMENT_MANIFEST_HASH_MISMATCH")
    m = verify(path)
    if (m.get("capture_state") != "COMPLETE" or m.get("authorizes_trades") is not False
            or m.get("authorizes_learning") is not False or m.get("evaluation_sealed") is not True):
        raise ValueError("UNSAFE_CAPTURE")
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
    bars_by_asset = reconstruir(rows, quote_metadata=True)
    output = {}
    for size, names in FAMILIES.items():
        coverage = Counter()
        regimes = Counter()
        by_asset = defaultdict(Counter)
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
            detectors={n:{b:dict(candidates=sum(c.values()),**{k:c[k] for k in LABELS})
                          for b,c in budgets.items()} for n,budgets in counts.items()},
            signals=signals,unique_entry_sequences=len({s["entry_sequence"] for s in signals}))
    if hashlib.sha256(manifest_path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError("DEVELOPMENT_MANIFEST_CHANGED")
    return dict(session=m["session"],manifest_sha256=expected_sha,
                status="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,windows=output)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session",type=Path)
    parser.add_argument("--development-sha",required=True)
    args=parser.parse_args()
    print(json.dumps(compare(args.session,args.development_sha),indent=2))
