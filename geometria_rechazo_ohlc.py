"""OHLC geometry audit. Descriptive only, no candidate selection or broker."""
from math import isfinite

def geometria(vela, nivel, direccion):
    o,c,h,l=(float(vela[k]) for k in ("open","close","high","low"))
    nivel=float(nivel)
    if direccion not in ("call","put"):
        raise ValueError("direccion invalida")
    if not all(isfinite(v) for v in (o,c,h,l,nivel)) or not l<=min(o,c)<=max(o,c)<=h:
        raise ValueError("geometria invalida")
    inferior=min(o,c)-l
    superior=h-max(o,c)
    return {
        "cuerpo":abs(c-o),
        "mecha_rechazo":inferior if direccion=="call" else superior,
        "mecha_opuesta":superior if direccion=="call" else inferior,
        "penetracion":max(0,nivel-l) if direccion=="call" else max(0,h-nivel),
        "recorrido":h-l,
    }
