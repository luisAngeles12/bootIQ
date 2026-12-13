"""V4: isolated causal structure hypothesis, offline only."""
from estrategia_rechazo_mecha_v3 import rechazo_mecha_v3
from estrategias_contexto_fresco import _salida

def rechazo_mecha_v4(minutos):
    nombre = "RECHAZO_MECHA_V4"
    base = rechazo_mecha_v3(minutos)
    d = base["direccion"]
    if not d:
        return _salida(nombre, base["razon"])
    contexto = minutos[-22:-2]
    campo = "high" if d == "call" else "low"
    # The last confirmed countertrend pivot must precede the sweep.
    pivotes = []
    for i in range(1, len(contexto)-1):
        a,b,c = (contexto[j][campo] for j in (i-1,i,i+1))
        if (a < b > c if d == "call" else a > b < c):
            pivotes.append((contexto[i]["from"], b))
    if not pivotes:
        return _salida(nombre, "SIN_PIVOTE_INTERNO_CONFIRMADO")
    t,nivel = pivotes[-1]
    cierre = minutos[-1]["close"]
    if not (cierre > nivel if d == "call" else cierre < nivel):
        return _salida(nombre, "ESTRUCTURA_INTERNA_NO_RECUPERADA")
    r = _salida(nombre, "RECUPERACION_PIVOTE_INTERNO", d, base["nivel_previo"])
    r["evidencia"] = {"pivote_from":t,"pivote_nivel":nivel,**base["evidencia"]}
    return r
