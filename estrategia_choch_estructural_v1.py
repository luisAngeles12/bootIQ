"""Offline CHOCH hypothesis; baseline copied unchanged from contexto_grafico.
No connection, production authority or learning.
"""
from estrategias_contexto_fresco import _validar, _salida
from contexto_mercado_fresco import diagnosticar_contexto

def detectar_cambio_estructura_choch(highs, lows, closes, opens=None, lookback=10):
    try:
        if len(closes) < lookback + 4:
            return 0, "sin datos suficientes para CHOCH"

        # CHOCH causal: las referencias incluyen la vela cerrada
        # inmediatamente anterior (-2), nunca la vela actual (-1).
        # Antes la ventana terminaba en -2 (exclusivo) y podia
        # volver a detectar una ruptura que ya sucedio en -2.
        highs_previos = highs[-lookback-1:-1]
        lows_previos = lows[-lookback-1:-1]

        ultimo_open = opens[-1] if opens else closes[-2]
        ultimo_close = closes[-1]
        ultimo_high = highs[-1]
        ultimo_low = lows[-1]

        max_prev = max(highs_previos)
        min_prev = min(lows_previos)

        rango = ultimo_high - ultimo_low
        cuerpo = abs(ultimo_close - ultimo_open)

        if rango <= 0:
            return 0, "rango inválido para CHOCH"

        fuerza_cuerpo = cuerpo / rango

        if fuerza_cuerpo < 0.45:
            return 0, "CHOCH débil: cuerpo insuficiente"

        if ultimo_close > max_prev:
            fuerza_ruptura = (ultimo_close - max_prev) / rango

            if fuerza_ruptura < 0.15:
                return 0, "CHOCH alcista débil: ruptura pequeña"

            if ultimo_close <= ultimo_open:
                return 0, "CHOCH alcista inválido: vela no alcista"

            return 1, "CHOCH alcista confirmado: ruptura con cuerpo"

        if ultimo_close < min_prev:
            fuerza_ruptura = (min_prev - ultimo_close) / rango

            if fuerza_ruptura < 0.15:
                return 0, "CHOCH bajista débil: ruptura pequeña"

            if ultimo_close >= ultimo_open:
                return 0, "CHOCH bajista inválido: vela no bajista"

            return -1, "CHOCH bajista confirmado: ruptura con cuerpo"

        return 0, "sin cambio de estructura"

    except Exception as e:
        print("Error detectando CHOCH:", e)
        return 0, "error CHOCH"


def choch_estructural(minutos):
    nombre="CHOCH_ESTRUCTURAL_V1"
    valido,razon=_validar(minutos,31)
    if not valido:
        return _salida(nombre,razon)
    if diagnosticar_contexto(minutos)["estado"] in ("SUCIO","CAOTICO"):
        return _salida(nombre,"VETO_ACTUAL")
    h,l,c,o=([v[k] for v in minutos] for k in ("high","low","close","open"))
    base,razon=detectar_cambio_estructura_choch(h,l,c,o)
    if not base:
        return _salida(nombre,razon)
    # Reuse the original 30-bar structural definition, excluding signal bar.
    anterior,reciente=minutos[-31:-16],minutos[-16:-1]
    ha,la=max(v["high"] for v in anterior),min(v["low"] for v in anterior)
    hr,lr=max(v["high"] for v in reciente),min(v["low"] for v in reciente)
    if base==1 and hr<ha and lr<la:
        return _salida(nombre,"RUPTURA_TRAS_ESTRUCTURA_BAJISTA","call",max(h[-11:-1]))
    if base==-1 and hr>ha and lr>la:
        return _salida(nombre,"RUPTURA_TRAS_ESTRUCTURA_ALCISTA","put",min(l[-11:-1]))
    return _salida(nombre,"SIN_ESTRUCTURA_CONTRARIA_PREVIA")
