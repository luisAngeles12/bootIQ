"""Fixed exploratory OHLC hypotheses. Closed history only, no trading authority.

Levels and typical range are calculated before the pattern under judgement.
Thresholds below are design choices, not fitted to outcomes.
"""
from statistics import median
from math import isfinite
from estrategias_contexto_fresco import _validar, rechazo_zona
from contexto_mercado_fresco import diagnosticar_contexto

NAMES=("GEO_BASE_UBICACION","GEO_RECHAZO_NIVEL","GEO_FALSA_RUPTURA_2","GEO_PULLBACK_TENDENCIA")

def levels(context):
    lo=min(v["low"] for v in context)
    hi=max(v["high"] for v in context)
    scale=median(v["high"]-v["low"] for v in context)
    return lo,hi,scale

def closing_strength(v,d):
    span=v["high"]-v["low"]
    if span<=0:
        return False
    sign=1 if d=="call" else -1
    return (sign*(v["close"]-v["open"])>0 and
            sign*(v["close"]-(v["high"]+v["low"])/2)>=0)

def room_near(v,d,lo,hi,scale):
    if scale<=0:
        return False
    price=v["close"]
    distance=price-lo if d=="call" else hi-price
    room=hi-price if d=="call" else price-lo
    return 0<distance<=scale and room>=scale

def candidates(history,regime):
    # Exactly the same 24-bar input as baseline; invalid OHLC or gaps fail closed.
    results={name:None for name in NAMES}
    if len(history)!=24 or not _validar(history,24)[0] or regime in ("SUCIO","CAOTICO","SIN_DATOS"):
        return results
    if any(not all(isfinite(v[k]) for k in ("open","high","low","close")) for v in history):
        return results
    previous,pen,confirm=history[-22:-2],history[-2],history[-1]
    lo,hi,scale=levels(previous)
    base=rechazo_zona(history,regime)["direccion"]
    if base and closing_strength(confirm,base) and room_near(confirm,base,lo,hi,scale):
        results["GEO_BASE_UBICACION"]=base

    if regime in ("RANGO","MIXTO"):
        previous=history[-21:-1]
        lo,hi,scale=levels(previous)
        v=history[-1]
        # A two-sided sweep is ambiguous; do not pick one side.
        if (v["low"]<lo)!=(v["high"]>hi):
            d="call" if v["low"]<lo else "put"
            wick=min(v["open"],v["close"])-v["low"] if d=="call" else v["high"]-max(v["open"],v["close"])
            if wick>=abs(v["close"]-v["open"]) and closing_strength(v,d) and room_near(v,d,lo,hi,scale):
                results["GEO_RECHAZO_NIVEL"]=d
        lo,hi,scale=levels(history[-22:-2])
        if (pen["low"]<lo)!=(pen["high"]>hi):
            d="call" if pen["low"]<lo else "put"
            extends=(confirm["close"]>pen["close"] if d=="call" else confirm["close"]<pen["close"])
            # Sweep may close inside or outside; require subsequent directional recovery.
            if extends and closing_strength(confirm,d) and room_near(confirm,d,lo,hi,scale):
                results["GEO_FALSA_RUPTURA_2"]=d

    prior=history[-22:-2]
    state=diagnosticar_contexto(prior)["estado"]
    lo,hi,scale=levels(prior)
    if scale>0 and state in ("TENDENCIA_ALCISTA","TENDENCIA_BAJISTA"):
        mean=sum(v["close"] for v in prior)/len(prior)
        if state=="TENDENCIA_ALCISTA":
            valid=(pen["close"]<pen["open"] and pen["low"]<=mean<=pen["high"]
                   and pen["close"]>=lo and closing_strength(confirm,"call")
                   and confirm["close"]>max(mean,pen["close"])
                   and confirm["close"]-mean<=scale and hi-confirm["close"]>=scale/2)
            if valid: results["GEO_PULLBACK_TENDENCIA"]="call"
        else:
            valid=(pen["close"]>pen["open"] and pen["low"]<=mean<=pen["high"]
                   and pen["close"]<=hi and closing_strength(confirm,"put")
                   and confirm["close"]<min(mean,pen["close"])
                   and mean-confirm["close"]<=scale and confirm["close"]-lo>=scale/2)
            if valid: results["GEO_PULLBACK_TENDENCIA"]="put"
    return results
