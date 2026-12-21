"""Frozen developmental impulse/pullback structure on 24 closed M1 bars.

20-bar impulse, three-bar pullback, one confirmation. The reference
is an impulse-only comparison on the same eligible window universe.
No orders, production integration or fitted thresholds.
"""
from math import isfinite
from statistics import median
from estrategias_contexto_fresco import _validar

NAMES=("IMP_REFERENCIA","IMP_RETROCESO_CONFIRMADO",
       "IMP_RETROCESO_SOMERO","IMP_RETROCESO_PROFUNDO")


def candidates(history,regime):
    out=dict.fromkeys(NAMES)
    if regime not in ("RANGO","MIXTO","TENDENCIA_ALCISTA","TENDENCIA_BAJISTA"):
        return out
    if len(history)!=24 or not _validar(history,24)[0]:
        return out
    if any(not all(type(v[k]) in (int,float) and isfinite(v[k]) and v[k]>0
                   for k in ("open","high","low","close")) for v in history):
        return out
    prior,pull,trigger=history[:20],history[20:23],history[-1]
    scale=median(v["high"]-v["low"] for v in prior)
    closes=[v["close"] for v in prior]
    move=closes[-1]-closes[0]
    path=sum(abs(b-a) for a,b in zip(closes,closes[1:]))
    if scale<=0 or path<=0 or abs(move)<2*scale or abs(move)/path<.5:
        return out
    sign=1 if move>0 else -1
    direction="call" if sign==1 else "put"
    out[NAMES[0]]=direction
    # Freeze start/end at observed closes of the impulse. A pullback
    # must retreat from its terminal close without undoing the impulse.
    trough=min(sign*v["low" if sign==1 else "high"] for v in pull)
    peak=max(sign*v["high" if sign==1 else "low"] for v in pull)
    start,end=sign*closes[0],sign*closes[-1]
    depth=(end-trough)/(end-start)
    if not 0<depth<1:
        return out
    # Reject a fresh extreme in the pullback, relative to prior range.
    prior_extreme=max(sign*v["high" if sign==1 else "low"] for v in prior)
    if peak>prior_extreme:
        return out
    pcs=[end,*(sign*v["close"] for v in pull)]
    if sum(b<a for a,b in zip(pcs,pcs[1:]))<2 or pcs[-1]>=end:
        return out
    span=trigger["high"]-trigger["low"]
    if not 0<span<=2.5*scale:
        return out
    close,op=sign*trigger["close"],sign*trigger["open"]
    last_extreme=sign*pull[-1]["high" if sign==1 else "low"]
    if close<=last_extreme or close-op<span/2:
        return out
    # The confirmation itself must not invalidate the impulse start.
    if sign*trigger["low" if sign==1 else "high"]<=start:
        return out
    out[NAMES[1]]=direction
    out[NAMES[2 if depth<=.5 else 3]]=direction
    return out
