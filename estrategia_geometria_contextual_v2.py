"""Four fixed structural refinements of V1; offline development only.

All features are from closed bars strictly before the replay target. The
level itself precedes the sweep. These are exploratory, not calibrated.
"""
from estrategia_geometria_contextual_v1 import candidates, levels

NAMES=("GEO_RECHAZO_TESTADO","GEO_RECHAZO_APROXIMACION",
       "GEO_FALSA_RUPTURA_TESTADA","GEO_FALSA_RUPTURA_CONFIRMACION")

def tested_level(prior,direction,lo,hi,scale):
    """At least two distinct touches, separated by >=3 bars, near prior extreme."""
    if scale<=0:
        return False
    if direction=="call":
        touches=[i for i,v in enumerate(prior) if v["low"]-lo<=scale/4]
    elif direction=="put":
        touches=[i for i,v in enumerate(prior) if hi-v["high"]<=scale/4]
    else:
        raise ValueError("INVALID_DIRECTION")
    return len(touches)>=2 and touches[-1]-touches[0]>=3

def approach(prior,direction,scale):
    """At least two of the last three close-to-close moves approach the level."""
    if scale<=0 or len(prior)<4:
        return False
    if direction not in ("call","put"):
        raise ValueError("INVALID_DIRECTION")
    sign=-1 if direction=="call" else 1
    c=[b["close"] for b in prior[-4:]]
    return sum(sign*(b-a)>0 for a,b in zip(c,c[1:]))>=2 and sign*(c[-1]-c[0])>=scale/2

def confirmed_sweep(pen,confirm,direction,lo,hi):
    """Dominant rejection wick, recovery beyond sweep midpoint, no opposite sweep."""
    if direction=="call":
        wick=min(pen["open"],pen["close"])-pen["low"]
        return (wick>=abs(pen["close"]-pen["open"])
                and confirm["close"]>(pen["high"]+pen["low"])/2
                and confirm["high"]<=hi)
    if direction=="put":
        wick=pen["high"]-max(pen["open"],pen["close"])
        return (wick>=abs(pen["close"]-pen["open"])
                and confirm["close"]<(pen["high"]+pen["low"])/2
                and confirm["low"]>=lo)
    raise ValueError("INVALID_DIRECTION")

def refinements(history,regime):
    # V1 validates history, selects direction and enforces room. No new
    # direction can be manufactured by the refinements.
    base=candidates(history,regime)
    result=dict.fromkeys(NAMES)
    d=base["GEO_RECHAZO_NIVEL"]
    if d:
        prior=history[-21:-1]
        lo,hi,scale=levels(prior)
        if tested_level(prior,d,lo,hi,scale):
            result["GEO_RECHAZO_TESTADO"]=d
        if approach(prior,d,scale):
            result["GEO_RECHAZO_APROXIMACION"]=d
    d=base["GEO_FALSA_RUPTURA_2"]
    if d:
        prior=history[-22:-2]
        lo,hi,scale=levels(prior)
        if tested_level(prior,d,lo,hi,scale):
            result["GEO_FALSA_RUPTURA_TESTADA"]=d
        if confirmed_sweep(history[-2],history[-1],d,lo,hi):
            result["GEO_FALSA_RUPTURA_CONFIRMACION"]=d
    return result
