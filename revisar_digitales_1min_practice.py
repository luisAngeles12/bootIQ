"""Consulta cuanto paga IQ Option por las opciones digitales de 1 minuto, strike a strike.

Solo lectura en PRACTICE: usa la conexion del bot y no envia ordenes. Tarda unos 3 minutos.
Uso: python revisar_digitales_1min_practice.py
"""
import json
import re
import time

PARES = ("EURUSD", "GBPUSD", "USDJPY", "EURJPY", "GBPJPY", "EURGBP", "AUDUSD", "USDCAD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD")
SUFIJOS = ("-op", "", "-OTC")
# Mejor acierto a 1 minuto medido en mercado real (PROTOCOLO_DIGITALES_1MIN_20261230.md, vela_3sd_contra).
MEJOR_ACIERTO = 53.2


def numero(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if 0 < x < 100 else None


def de_precios(mensaje):
    """[(strike, venta call, venta put)] del canal price-splitter."""
    return [(str(p.get("strike")), numero((p.get("call") or {}).get("ask")), numero((p.get("put") or {}).get("ask")))
            for p in mensaje.get("prices", [])]


def de_cotizaciones(mensaje):
    """Lo mismo del canal instrument-quotes; el simbolo termina en C o P y el strike (o SPT)."""
    lados = {}
    for q in mensaje.get("quotes", []):
        precio = numero((q.get("price") or {}).get("ask"))
        for s in q.get("symbols", []):
            m = re.search(r"M([CP])(SPT|\d+)$", s)
            if m:
                strike = m[2] if m[2] == "SPT" else f"{int(m[2]) / 1e6:g}"
                lados.setdefault(strike, {})[m[1]] = precio
    return [(k, v.get("C"), v.get("P")) for k, v in lados.items()]


def texto(filas):
    """El precio de compra es tambien el acierto minimo: a 55 hay que acertar 55 de cada 100."""
    t = []
    for strike, c, p in sorted(filas, key=lambda f: (f[0] != "SPT", f[0])):
        if c is None and p is None:
            continue
        pago = lambda a: "  --  " if a is None else f"{100 * (100 - a) / a:5.0f}%"
        minimo = lambda a: " -- " if a is None else f"{a:4.1f}"
        margen = "" if c is None or p is None else f" margen {c + p - 100:4.1f}"
        t.append(f"    {strike:>10s} call paga {pago(c)} (minimo {minimo(c)}) | put paga {pago(p)} (minimo {minimo(p)}){margen}")
    return t


def consultar(iq, activo, numero_activo, segundos=4.0):
    """Ultimo mensaje de cada vencimiento recibido para un activo."""
    api, recibido = iq.api, {}
    api.client_price_generated = None
    api.instruments = None
    iq.subscribe_strike_list(activo, 1)
    api.subscribe_digital_price_splitter(numero_activo)
    api.send_websocket_request("sendMessage", {"name": "digital-option-instruments.get-instruments", "version": "3.0",
                                               "body": {"instrument_type": "digital-option", "asset_id": numero_activo}})
    fin = time.time() + segundos
    while time.time() < fin:
        m = api.client_price_generated
        if m and m.get("asset_id", numero_activo) == numero_activo:
            recibido[("precios", m.get("instrument_index"))] = m
        q = api.instrument_quotes_generated_raw_data[activo][60]
        if q:
            recibido[("cotizaciones", "1 min")] = q["msg"]
        time.sleep(.02)
    instrumentos = api.instruments
    api.unsubscribe_digital_price_splitter(numero_activo)
    api.unsubscribe_instrument_quites_generated(activo, 1)
    return recibido, instrumentos


def periodos(instrumentos):
    """{indice: periodo en segundos} de la lista de instrumentos, si llega."""
    lista = (instrumentos or {}).get("instruments", []) if isinstance(instrumentos, dict) else []
    return {x["index"]: x.get("period") for x in lista if isinstance(x, dict) and "index" in x}


def abiertos(lista, ahora):
    """{nombre: numero} de las digitales abiertas ahora segun la lista de IQ."""
    r = {}
    for x in (lista or {}).get("underlying", []):
        horario = x.get("schedule") or []
        if not x.get("is_suspended") and any(h["open"] <= ahora < h["close"] for h in horario):
            r[str(x.get("underlying") or x.get("name"))] = int(x["active_id"])
    return r


def pedir_lista(iq, segundos=10.0):
    api = iq.api
    api.underlying_list_data = None
    api.get_digital_underlying()
    api.send_websocket_request("sendMessage", {"name": "digital-option-instruments.get-underlying-list", "version": "1.0",
                                               "body": {"filter_suspended": True}})
    fin = time.time() + segundos
    while time.time() < fin and not (api.underlying_list_data or {}).get("underlying"):
        time.sleep(.05)
    return api.underlying_list_data


def elegir(digitales, catalogo):
    """Pares conocidos dentro de la lista digital; sin lista, los del catalogo del bot."""
    fuente = digitales or catalogo
    return {p + s: int(fuente[p + s]) for p in PARES for s in SUFIJOS if p + s in fuente}


def main():
    import conexion
    import estado
    import iqoptionapi.constants as codigos

    conexion.conectar()
    iq = estado.Iq
    if iq.get_balance_mode() != "PRACTICE":
        raise SystemExit("BLOQUEADO: la cuenta no es PRACTICE.")
    print("\nSolo consulta: no se envian ordenes.", time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))
    digitales = abiertos(pedir_lista(iq), time.time())
    print(f"Digitales abiertas segun IQ: {len(digitales)}", ", ".join(sorted(digitales)) or "(sin respuesta: uso el catalogo del bot)")
    muestra, con_precio = None, 0
    for activo, numero_activo in elegir(digitales, codigos.ACTIVES).items():
        codigos.ACTIVES[activo] = numero_activo
        recibido, instrumentos = consultar(iq, activo, numero_activo)
        duracion = periodos(instrumentos)
        for (canal, indice), m in recibido.items():
            muestra = muestra or m
            lineas = texto(de_precios(m) if canal == "precios" else de_cotizaciones(m))
            if not lineas:
                continue
            con_precio += 1
            d = 60 if canal == "cotizaciones" else duracion.get(indice)
            print(f"{activo} | vencimiento {'desconocido, indice ' + str(indice) if d is None else str(d // 60) + ' min'} | {canal}")
            print("\n".join(lineas if d in (60, None) else lineas[:1]), flush=True)
    print(f"\nTablas con precio: {con_precio}. Mejor acierto medido a 1 minuto en mercado real: {MEJOR_ACIERTO}%.")
    print("Una digital solo interesa si su minimo es menor que ese numero.")
    print("MUESTRA:", json.dumps(muestra)[:1200] if muestra else "ningun mensaje recibido")


if __name__ == "__main__":
    main()
