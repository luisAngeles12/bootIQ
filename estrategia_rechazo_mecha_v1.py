"""Experimental rejection: distinguish wick rejection from failed closed breakout.
No broker, no learning, no production authorization.
"""
from estrategias_contexto_fresco import _validar, _salida
from contexto_mercado_fresco import diagnosticar_contexto

def rechazo_mecha(minutos):
    nombre = "RECHAZO_MECHA_V1"
    valido, razon = _validar(minutos, 22)
    if not valido:
        return _salida(nombre, razon)
    contexto, barrido, confirmacion = minutos[-22:-2], *minutos[-2:]
    if diagnosticar_contexto(contexto)["estado"] != "RANGO":
        return _salida(nombre, "REGIMEN_PREVIO_INCOMPATIBLE")
    if diagnosticar_contexto(minutos)["estado"] in ("SUCIO", "CAOTICO"):
        return _salida(nombre, "VETO_ACTUAL")
    soporte = min(v["low"] for v in contexto)
    resistencia = max(v["high"] for v in contexto)
    # A wick rejection closes inside the old range, unlike a closed breakout.
    if barrido["low"] < soporte and barrido["high"] > resistencia:
        return _salida(nombre, "BARRIDO_AMBIGUO")
    if (barrido["low"] < soporte <= barrido["open"]
            and soporte < barrido["close"] < resistencia
            and barrido["high"] <= resistencia
            and barrido["high"] < confirmacion["close"] < resistencia
            and confirmacion["low"] >= soporte):
        return _salida(nombre, "RECHAZO_SOPORTE_CONFIRMADO", "call", soporte)
    if (barrido["high"] > resistencia >= barrido["open"]
            and soporte < barrido["close"] < resistencia
            and barrido["low"] >= soporte
            and soporte < confirmacion["close"] < barrido["low"]
            and confirmacion["high"] <= resistencia):
        return _salida(nombre, "RECHAZO_RESISTENCIA_CONFIRMADO", "put", resistencia)
    return _salida(nombre, "SIN_RECHAZO_CONFIRMADO")
