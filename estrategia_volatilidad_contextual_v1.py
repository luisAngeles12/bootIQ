"""Four prespecified contrasts of closed-bar context; development only.

Split aligned compression by space/new extreme and level rejection by
relative volatility. The parent owns direction and all eligibility checks.
"""
from statistics import median
from estrategia_movimiento_contextual_v1 import candidates as movement
from estrategia_geometria_contextual_v1 import candidates as geometry, levels

NAMES = ("VOL_COMPRESION_ESPACIO", "VOL_COMPRESION_EXTREMO",
         "VOL_RECHAZO_CONTRACCION", "VOL_RECHAZO_EXPANSION")


def context_features(prior, trigger, direction):
    lo, hi, scale = levels(prior)
    earlier = median(v["high"] - v["low"] for v in prior[:15])
    recent = median(v["high"] - v["low"] for v in prior[15:])
    if scale <= 0 or earlier <= 0:
        return None
    sign = 1 if direction == "call" else -1
    close = trigger["close"]
    room = hi - close if sign == 1 else close - lo
    return dict(room=room / scale, relative_volatility=recent / earlier,
                signed_prior_move=sign * (prior[-1]["close"] - prior[0]["close"]) / scale,
                trigger_range=(trigger["high"] - trigger["low"]) / scale)


def contrasts(history, regime):
    out = dict.fromkeys(NAMES)
    features = {}
    if regime not in ("RANGO", "MIXTO", "TENDENCIA_ALCISTA", "TENDENCIA_BAJISTA"):
        return out, features
    for parent, direction, prior in (
        ("MOV_COMPRESION_ALINEADA", movement(history, regime)["MOV_COMPRESION_ALINEADA"], history[:20]),
        ("GEO_RECHAZO_NIVEL", geometry(history, regime)["GEO_RECHAZO_NIVEL"], history[-21:-1]),
    ):
        if not direction:
            continue
        f = context_features(prior, history[-1], direction)
        if f is None:
            continue
        features[parent] = f
        if parent == "MOV_COMPRESION_ALINEADA":
            if f["room"] >= 1:
                out[NAMES[0]] = direction
            elif f["room"] < 0:
                out[NAMES[1]] = direction
        elif f["relative_volatility"] <= 1:
            out[NAMES[2]] = direction
        else:
            out[NAMES[3]] = direction
    return out, features
