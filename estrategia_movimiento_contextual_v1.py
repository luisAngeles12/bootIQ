"""Exploratory compression and exhaustion hypotheses; closed 24-bar context only.

Thresholds fixed before replay. No orders or learning. The 20-bar reference
precedes the three-bar pattern and terminal trigger, avoiding moving levels.
"""
from math import isfinite
from statistics import median
from estrategias_contexto_fresco import _validar
from estrategia_geometria_contextual_v1 import closing_strength

NAMES=("MOV_COMPRESION_RUPTURA","MOV_COMPRESION_ALINEADA",
       "MOV_AGOTAMIENTO","MOV_AGOTAMIENTO_ZONA")

def candidates(history,regime):
    out=dict.fromkeys(NAMES)
    if len(history)!=24 or regime not in ("RANGO","MIXTO","TENDENCIA_ALCISTA","TENDENCIA_BAJISTA"):
        return out
    if not _validar(history,24)[0] or any(not all(isfinite(v[k]) for k in ("open","high","low","close")) for v in history):
        return out
    prior,pattern,trigger=history[:20],history[20:23],history[-1]
    scale=median(v["high"]-v["low"] for v in prior)
    span=trigger["high"]-trigger["low"]
    if scale<=0 or not 0<span<=2.5*scale:
        return out
    hi=max(v["high"] for v in pattern)
    lo=min(v["low"] for v in pattern)
    body=abs(trigger["close"]-trigger["open"])
    compression=(hi-lo<=2*scale and all(v["high"]-v["low"]<=scale for v in pattern))
    if compression and body>=span/2 and not (trigger["high"]>hi and trigger["low"]<lo):
        for direction,breakout,alignment in (
            ("call",trigger["close"]>hi,prior[-1]["close"]>prior[0]["close"]),
            ("put",trigger["close"]<lo,prior[-1]["close"]<prior[0]["close"])):
            if breakout and closing_strength(trigger,direction):
                out["MOV_COMPRESION_RUPTURA"]=direction
                if alignment:
                    out["MOV_COMPRESION_ALINEADA"]=direction
    # Three consecutive closed moves (including the last prior close)
    # followed by a new local extreme and an opposing body.
    closes=[prior[-1]["close"],*(v["close"] for v in pattern)]
    if body>=span*.4:
        for direction,sign,new_extreme,zone in (
            ("put",1,trigger["high"]>hi and trigger["low"]>=lo,
             trigger["high"]>max(v["high"] for v in prior)),
            ("call",-1,trigger["low"]<lo and trigger["high"]<=hi,
             trigger["low"]<min(v["low"] for v in prior))):
            approach=all(sign*(b-a)>0 for a,b in zip(closes,closes[1:])) and sign*(closes[-1]-closes[0])>=scale
            midpoint=(pattern[-1]["high"]+pattern[-1]["low"])/2
            recovery=(trigger["close"]<midpoint if direction=="put" else trigger["close"]>midpoint)
            if approach and new_extreme and recovery and closing_strength(trigger,direction):
                out["MOV_AGOTAMIENTO"]=direction
                if zone:
                    out["MOV_AGOTAMIENTO_ZONA"]=direction
    return out
