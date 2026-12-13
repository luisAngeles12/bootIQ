"""Experimental variable-duration pullback; offline only."""
from estrategia_pullback_ema_estructural_v1 import ema_causal
from estrategias_contexto_fresco import _validar, _salida
from contexto_mercado_fresco import diagnosticar_contexto

def pullback_ema_v2(minutos):
    nombre="PULLBACK_EMA_ESTRUCTURAL_V2"
    valido,razon=_validar(minutos,130)
    if not valido:
        return _salida(nombre,razon)
    if diagnosticar_contexto(minutos)["estado"] in ("SUCIO","CAOTICO"):
        return _salida(nombre,"VETO_ACTUAL")
    q=minutos[-1]
    d="call" if q["close"]>q["open"] else "put" if q["close"]<q["open"] else None
    if not d:
        return _salida(nombre,"SIN_CONFIRMACION")
    signo=1 if d=="call" else -1
    # Maximal consecutive opposing-body sequence, not a fitted duration.
    i=len(minutos)-2
    while i>=0 and signo*(minutos[i]["close"]-minutos[i]["open"])<0:
        i-=1
    previo=minutos[:i+1]
    retroceso=minutos[i+1:-1]
    if not retroceso or len(previo)<128:
        return _salida(nombre,"SIN_RETROCESO_O_CONTEXTO")
    cierres=[v["close"] for v in previo]
    lenta=ema_causal(cierres,21)
    rapida=ema_causal(cierres,9)
    anterior=ema_causal(cierres[:-1],21)
    if not (signo*(rapida-lenta)>0 and signo*(lenta-anterior)>0 and signo*(cierres[-1]-lenta)>0):
        return _salida(nombre,"TENDENCIA_PREVIA_INCOMPATIBLE")
    if d=="call":
        valido=(min(v["low"] for v in retroceso)<=lenta and
                all(v["close"]>=lenta for v in retroceso) and
                q["close"]>retroceso[-1]["high"] and q["low"]>=lenta)
    else:
        valido=(max(v["high"] for v in retroceso)>=lenta and
                all(v["close"]<=lenta for v in retroceso) and
                q["close"]<retroceso[-1]["low"] and q["high"]<=lenta)
    if not valido:
        return _salida(nombre,"SIN_RECUPERACION_VALIDADA")
    r=_salida(nombre,"RETROCESO_VARIABLE_CONFIRMADO",d,lenta)
    r["evidencia"]={"duracion_velas":len(retroceso),"ema_previa":lenta}
    return r
