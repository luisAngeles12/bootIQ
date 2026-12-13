"""V3: isolated geometric hypothesis, not an authorized trading strategy.
Compare against V1 and the original penetration/body condition.
"""
from estrategia_rechazo_mecha_v1 import rechazo_mecha
from estrategias_contexto_fresco import _salida
from geometria_rechazo_ohlc import geometria

def rechazo_mecha_v3(minutos):
    nombre = "RECHAZO_MECHA_V3"
    base = rechazo_mecha(minutos)
    d = base["direccion"]
    if not d:
        return _salida(nombre, base["razon"])
    g = geometria(minutos[-2], base["nivel_previo"], d)
    # Structural hypothesis: rejection wick dominates the candle body.
    # No fitted numerical cutoff, and no claim of observed order flow.
    if g["mecha_rechazo"] <= g["cuerpo"]:
        return _salida(nombre, "MECHA_NO_DOMINA_CUERPO")
    r = _salida(nombre, "GEOMETRIA_RECHAZO_V3", d, base["nivel_previo"])
    r["evidencia"] = g
    return r
