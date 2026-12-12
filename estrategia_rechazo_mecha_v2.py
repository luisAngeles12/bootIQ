"""Experimental rejection V2.

Adds descriptive OHLC hypotheses to the confirmed V1 sequence:
- prior range has repeated zone contact;
- the sweep has a meaningful opposing wick;
- recovery closes through the middle of the prior range;
- the confirmation preserves the rejected zone.

No intrabar broker evidence is available here. No production gate is changed.
"""
from statistics import median

from estrategias_contexto_fresco import _salida, _validar
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_rechazo_mecha_v1 import rechazo_mecha


def _zona_tocada(contexto, nivel, lado, tolerancia):
    if lado == "soporte":
        return sum(v["low"] <= nivel + tolerancia for v in contexto)
    return sum(v["high"] >= nivel - tolerancia for v in contexto)


def rechazo_mecha_v2(minutos):
    nombre = "RECHAZO_MECHA_V2"
    valido, razon = _validar(minutos, 22)
    if not valido:
        return _salida(nombre, razon)

    contexto = minutos[-22:-2]
    barrido = minutos[-2]
    confirmacion = minutos[-1]

    if diagnosticar_contexto(contexto)["estado"] != "RANGO":
        return _salida(nombre, "REGIMEN_PREVIO_INCOMPATIBLE")
    if diagnosticar_contexto(minutos)["estado"] in ("SUCIO", "CAOTICO"):
        return _salida(nombre, "VETO_ACTUAL")

    v1 = rechazo_mecha(minutos)
    if v1["direccion"] is None:
        return _salida(nombre, v1["razon"])

    soporte = min(v["low"] for v in contexto)
    resistencia = max(v["high"] for v in contexto)
    ancho = resistencia - soporte
    recorridos = [
        float(v["high"]) - float(v["low"])
        for v in contexto
    ]
    rango_mediano = median(recorridos)
    tolerancia_zona = 0.10 * rango_mediano

    if ancho <= 0:
        return _salida(nombre, "RANGO_PREVIO_INVALIDO")

    if v1["direccion"] == "call":
        toques = _zona_tocada(contexto, soporte, "soporte", tolerancia_zona)
        mecha = soporte - min(
            float(barrido["low"]),
            soporte,
        )
        cuerpo = abs(float(barrido["close"]) - float(barrido["open"]))
        mecha_opuesta = float(barrido["high"]) - max(
            float(barrido["open"]),
            float(barrido["close"]),
        )
        recuperacion = float(confirmacion["close"]) - soporte
        medio = soporte + ancho * 0.50

        if toques < 2:
            return _salida(nombre, "CALIDAD_SOPORTE_INSUFICIENTE")
        if mecha < 0.20 * rango_mediano:
            return _salida(nombre, "PENETRACION_INSUFICIENTE")
        if mecha < 0.75 * cuerpo:
            return _salida(nombre, "AGOTAMIENTO_MECHA_DEBIL")
        if mecha_opuesta > mecha:
            return _salida(nombre, "RECHAZO_SUPERIOR_AMBIGUO")
        if recuperacion < ancho * 0.50:
            return _salida(nombre, "RECUPERACION_ESTRUCTURAL_DEBIL")
        if float(confirmacion["close"]) <= medio:
            return _salida(nombre, "CONFIRMACION_NO_CRUZA_MEDIO")

        evidencia = {
            "toques_zona": toques,
            "penetracion_ratio": round(mecha / rango_mediano, 4),
            "recuperacion_ratio": round(recuperacion / ancho, 4),
        }
        r = _salida(nombre, "RECHAZO_ESTRUCTURAL_SOPORTE_V2", "call", soporte)
        r["evidencia"] = evidencia
        r["nombre_v1"] = v1["razon"]
        return r

    toques = _zona_tocada(contexto, resistencia, "resistencia", tolerancia_zona)
    mecha = max(
        float(barrido["high"]),
        resistencia,
    ) - resistencia
    cuerpo = abs(float(barrido["close"]) - float(barrido["open"]))
    mecha_opuesta = min(
        float(barrido["open"]),
        float(barrido["close"]),
    ) - float(barrido["low"])
    recuperacion = resistencia - float(confirmacion["close"])
    medio = soporte + ancho * 0.50

    if toques < 2:
        return _salida(nombre, "CALIDAD_RESISTENCIA_INSUFICIENTE")
    if mecha < 0.20 * rango_mediano:
        return _salida(nombre, "PENETRACION_INSUFICIENTE")
    if mecha < 0.75 * cuerpo:
        return _salida(nombre, "AGOTAMIENTO_MECHA_DEBIL")
    if mecha_opuesta > mecha:
        return _salida(nombre, "RECHAZO_INFERIOR_AMBIGUO")
    if recuperacion < ancho * 0.50:
        return _salida(nombre, "RECUPERACION_ESTRUCTURAL_DEBIL")
    if float(confirmacion["close"]) >= medio:
        return _salida(nombre, "CONFIRMACION_NO_CRUZA_MEDIO")

    evidencia = {
        "toques_zona": toques,
        "penetracion_ratio": round(mecha / rango_mediano, 4),
        "recuperacion_ratio": round(recuperacion / ancho, 4),
    }
    r = _salida(nombre, "RECHAZO_ESTRUCTURAL_RESISTENCIA_V2", "put", resistencia)
    r["evidencia"] = evidencia
    r["nombre_v1"] = v1["razon"]
    return r
