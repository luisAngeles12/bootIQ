"""Exploratory fixed level approach / speed diagnostic. No trade authority."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from math import isfinite

from almacenar_intravela_v2 import verify,open_segment
from comparar_familias_intravela_desarrollo import checked_manifest
from auditar_minutos_intravela_v3 import reconstruir
from auditar_procesamiento_intravela_v2 import summarize
from reconciliar_resultados_intravela_v2 import PrefixContext,later_reference,development_label
from contexto_mercado_fresco import diagnosticar_contexto
from cribar_compresion_m1 import ASSETS,proxy_label
from contrastar_archivos_m1 import load_archive,exclude_overlaps,metrics
from auditar_robustez_familias_intravela import summary

NAMES=("APPROACH_ACCEL_CONTINUATION","APPROACH_DECEL_REVERSAL")
REGIMES=("RANGO","MIXTO","TENDENCIA_ALCISTA","TENDENCIA_BAJISTA")


def detect(history,regime):
    """18 closed reference bars then six approach bars; no target data."""
    if len(history)!=24 or regime not in REGIMES:
        return None
    try:
        if any(type(v["from"]) is not int or v["from"]%60 or v["end"]!=v["from"]+60 or
               not all(type(v[k]) in (float,int) and isfinite(v[k]) and v[k]>0 for k in ("open","high","low","close")) or
               not v["low"]<=min(v["open"],v["close"])<=max(v["open"],v["close"])<=v["high"] for v in history):
            return None
        if any(b["from"]-a["from"]!=60 for a,b in zip(history,history[1:])):
            return None
    except (KeyError,TypeError,ValueError,OverflowError):
        return None
    reference,approach=history[:18],history[18:]
    lo=min(v["low"] for v in reference)
    hi=max(v["high"] for v in reference)
    scale=median(v["high"]-v["low"] for v in reference)
    if scale<=0 or hi-lo<2*scale:
        return None
    closes=[reference[-1]["close"],*(v["close"] for v in approach)]
    if not all(lo<=c<=hi for c in closes):
        return None
    found=[]
    for sign,level in ((1,hi),(-1,lo)):
        start=sign*(level-closes[0])
        end=sign*(level-closes[-1])
        first=sign*(closes[3]-closes[0])
        last=sign*(closes[-1]-closes[3])
        # Both three-minute segments approach the same fixed level.
        # Distances in units of prior typical range; numerical ties abstain.
        if start>=scale and 0<=end<=scale/2 and first>0 and last>0 and abs(first-last)>scale*1e-9:
            accel=last>first
            d=sign if accel else -sign
            found.append((NAMES[0] if accel else NAMES[1],"call" if d>0 else "put"))
    return found[0] if len(found)==1 else None


def summarize_rows(rows,evaluated):
    return {n:metrics([x for x in rows if x["detector"]==n],evaluated) for n in NAMES}


def m1(sources,progress=None):
    if not sources or len({(s["archive"],s["member"]) for s in sources})!=len(sources):
        raise ValueError("DUPLICATE_OR_EMPTY_SOURCES")
    rows=[]
    cover=Counter()
    for i,s in enumerate(exclude_overlaps(sources),1):
        scope="EXISTING_FIVE" if s["asset"] in ASSETS else "OTHER_ASSETS_STRESS_ONLY"
        bars=s["bars"]
        for j in range(24,len(bars)):
            h,t=bars[j-24:j],bars[j]
            if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):
                continue
            regime=diagnosticar_contexto(h)["estado"]
            if regime not in REGIMES:
                continue
            cover[scope]+=1
            signal=detect(h,regime)
            if signal:
                n,d=signal
                rows.append(dict(detector=n,direction=d,minute=t["from"],session=s["sha256"],asset=s["asset"],
                                 scope=scope,archive=s["archive"],labels={"100":proxy_label(t,d)}))
        if progress:progress(i,len(sources))
    return dict(status="DEVELOPMENT_M1_PROXY_ONLY",authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                evaluated=dict(cover),all=summarize_rows(rows,sum(cover.values())),
                by_scope={k:summarize_rows([r for r in rows if r["scope"]==k],v) for k,v in cover.items()},
                by_archive={a:{n:summary([r for r in rows if r["archive"]==a and r["detector"]==n]) for n in NAMES}
                            for a in sorted({s["archive"] for s in sources})})


def replay(path,sha):
    path=Path(path);m=checked_manifest(path,sha)
    if verify(path)!=m:raise ValueError("MANIFEST_MISMATCH")
    rows=[]
    for seg in m["segments"]:
        with open_segment(path/seg["file"],"rt") as f:
            rows.extend(json.loads(line) for line in f)
    if not rows or summarize(rows,high_resolution=True)["total"]["missing_processing"]:
        raise ValueError("REPLAY_REQUIRES_HIGH_RESOLUTION")
    for values,strict in (([r["sequence"] for r in rows],True),
                          ([r["processing_perf"]["received_ns"] for r in rows],False),
                          ([r["processing_perf"]["normalized_ns"] for r in rows],False)):
        if any(b<a or (strict and b==a) for a,b in zip(values,values[1:])):
            raise ValueError("INVALID_REPLAY_ORDER")
    index={r["sequence"]:r for r in rows}
    by_asset=defaultdict(list)
    for r in rows:
        if r["channel"]=="candles-generated":by_asset[r["asset"]].append(r)
    evaluated=0;signals=[]
    for a,bars in reconstruir(rows,quote_metadata=True).items():
        obs=by_asset[a];ctx=PrefixContext(obs)
        ticks=[r["processing_perf"]["received_ns"] for r in obs]
        for j in range(24,len(bars)):
            h,t=bars[j-24:j],bars[j]
            if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])) or not t.get("entry_observation"):
                continue
            seq=t["entry_observation"]["sequence"]
            entry=index[seq]
            # More conservative than normalization-prefix: history must be ready at receipt.
            _,causal=ctx.context(h,seq,entry["processing_perf"]["received_ns"])
            if causal is None:continue
            regime=diagnosticar_contexto(causal)["estado"]
            if regime not in REGIMES:continue
            evaluated+=1
            signal=detect(causal,regime)
            if not signal:continue
            n,d=signal
            ref=later_reference(obs,ticks,entry,t["from"],entry["processing_perf"]["normalized_ns"]+100_000_000)
            signals.append(dict(detector=n,asset=a,minute=t["from"],session=m["session"],direction=d,
                                labels={"100":development_label(ref,t,index,a,d)}))
    if hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest()!=sha:
        raise ValueError("MANIFEST_CHANGED")
    return dict(status="DEVELOPMENT_RECEIPT_PREFIX_ONLY",authorizes_trades=False,authorizes_learning=False,
                evaluation_sealed=True,manifest_sha256=sha,session=m["session"],evaluated=evaluated,
                results=summarize_rows(signals,evaluated),signals=signals)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan",type=Path)
    g.add_argument("--capture",type=Path)
    p.add_argument("--sha")
    a=p.parse_args()
    if a.plan:
        plan=json.loads(a.plan.read_bytes())
        if plan.get("purpose")!="ALL_ARCHIVE_PORTABILITY_STRESS_ONLY":raise ValueError("INVALID_PLAN")
        if len({x["sha256"] for x in plan["archives"]})!=len(plan["archives"]):raise ValueError("DUPLICATE_ARCHIVE")
        sources=[s for x in plan["archives"] for s in load_archive(a.plan.parent/x["path"],x["sha256"])]
        r=m1(sources,lambda i,n:print(f"{i}/{n}",file=__import__("sys").stderr,flush=True))
    else:
        if not a.sha:p.error("--sha is required for a capture")
        r=replay(a.capture,a.sha)
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":main()
