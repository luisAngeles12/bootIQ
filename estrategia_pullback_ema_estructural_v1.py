"""Offline structural pullback hypothesis. No broker or production authority."""
from estrategias_contexto_fresco import _validar, _salida
from contexto_mercado_fresco import diagnosticar_contexto

def ema_causal(cierres, periodo):
    valor=float(cierres[0])
    alfa=2/(periodo+1)
    for c in cierres[1:]:
        valor=alfa*float(c)+(1-alfa)*valor
    return valor

def pullback_ema_estructural(minutos):
    nombre="PULLBACK_EMA_ESTRUCTURAL_V1"
    valido,razon=_validar(minutos,130)
    if not valido:
        return _salida(nombre,razon)
    if diagnosticar_contexto(minutos)["estado"] in ("SUCIO","CAOTICO"):
        return _salida(nombre,"VETO_ACTUAL")
    previo,b,q=minutos[:-2],*minutos[-2:]
    cierres=[v["close"] for v in previo]
    lenta=ema_causal(cierres,21)
    rapida=ema_causal(cierres,9)
    lenta_anterior=ema_causal(cierres[:-1],21)
    # Establish direction before the pullback, not after its confirmation.
    if rapida>lenta>lenta_anterior and previo[-1]["close"]>lenta:
        if b["close"]<b["open"] and b["low"]<=lenta and b["close"]>=lenta and q["close"]>b["high"] and q["low"]>=lenta:
            return _salida(nombre,"RETROCESO_Y_RECUPERACION_ALCISTA","call",lenta)
    elif rapida<lenta<lenta_anterior and previo[-1]["close"]<lenta:
        if b["close"]>b["open"] and b["high"]>=lenta and b["close"]<=lenta and q["close"]<b["low"] and q["high"]<=lenta:
            return _salida(nombre,"RETROCESO_Y_RECUPERACION_BAJISTA","put",lenta)
    return _salida(nombre,"SIN_SECUENCIA_CONFIRMADA")
