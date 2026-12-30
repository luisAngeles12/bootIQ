"""Lista lo que IQ Option ofrece a corto plazo FUERA de OTC y si su precio sigue al mercado real.

Solo lectura en PRACTICE: usa la conexion del bot y no envia ordenes.
Uso: python revisar_activos_1min_practice.py
"""
import time

import requests


def catalogo(init):
    """(tipo, nombre, pago) de los activos abiertos que no son OTC."""
    filas = []
    for tipo, bloque in init.items():
        if not isinstance(bloque, dict) or not isinstance(bloque.get("actives"), dict):
            continue
        for x in bloque["actives"].values():
            nombre = str(x.get("name", "")).split(".")[-1]
            if x.get("enabled") and not x.get("is_suspended") and nombre and "OTC" not in nombre.upper():
                comision = ((x.get("option") or {}).get("profit") or {}).get("commission")
                filas.append((tipo, nombre, None if comision is None else 100 - comision))
    return sorted(filas, key=lambda f: (f[0], f[1]))


def correlacion(a, b):
    """Correlacion de los movimientos de las velas comunes; None si hay menos de 60."""
    t = sorted(set(a) & set(b))
    if len(t) < 60:
        return None
    x, y = [a[k] for k in t], [b[k] for k in t]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    d = (sum((i - mx) ** 2 for i in x) * sum((j - my) ** 2 for j in y)) ** .5
    return sum((i - mx) * (j - my) for i, j in zip(x, y)) / d if d else None


def main():
    import conexion
    import estado

    conexion.conectar()
    if estado.Iq.get_balance_mode() != "PRACTICE":
        raise SystemExit("BLOQUEADO: la cuenta no es PRACTICE.")
    filas = catalogo(estado.Iq.get_all_init_v2(timeout=15) or {})
    print(len(filas), "activos abiertos fuera de OTC (tipo, nombre, pago %):")
    for f in filas:
        print("  ", *f)
    for nombre in sorted({n for _, n, _ in filas}):
        base = nombre.split(":")[0].split("-")[0].upper()
        if base not in ("BTCUSD", "ETHUSD"):
            continue
        iq = {int(k["from"]): k["close"] / k["open"] - 1 for k in estado.Iq.get_candles(nombre, 60, 180, time.time()) or []}
        r = requests.get("https://fapi.binance.com/fapi/v1/klines", params={"symbol": base + "T", "interval": "1m", "limit": 200}, timeout=10)
        r.raise_for_status()
        real = {k[0] // 1000: float(k[4]) / float(k[1]) - 1 for k in r.json()}
        c = correlacion(iq, real)
        print(nombre, "correlacion con Binance:", "sin datos" if c is None else f"{c:.2f}",
              "" if c is None else "SIGUE AL MERCADO" if c > .9 else "NO UTILIZABLE con este modelo")


if __name__ == "__main__":
    main()
