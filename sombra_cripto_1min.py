"""Bot en SOMBRA: BTC y ETH, expiracion de 1 minuto, sesiones de 20 operaciones.

No se conecta al broker, no usa credenciales y no envia ordenes. Lee precios publicos de Binance,
calcula la senal del modelo congelado y anota que habria pasado. Sirve para juzgar el modelo con
datos posteriores a su seleccion (RESULTADO_1MIN_SESION20_20261230.md).

Uso: python sombra_cripto_1min.py [--minutos N] [--pago 0.85] [--resumen]
"""
import argparse
import csv
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import joblib
import numpy as np
import pandas as pd
import requests

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(RAIZ, "investigacion_replay_20261230"))
from minuto_binario import UMBRAL, variables  # noqa: E402

API = "https://fapi.binance.com/fapi/v1/"
OPERA = ("BTCUSDT", "ETHUSDT")
# Las demas solo aportan la media del mercado que usa el modelo.
PARES = ("AAVEUSDT", "ADAUSDT", "ATOMUSDT", "AVAXUSDT", "BCHUSDT", "BNBUSDT", "BTCUSDT", "DOGEUSDT", "DOTUSDT", "ETCUSDT",
         "ETHUSDT", "FILUSDT", "LINKUSDT", "LTCUSDT", "NEARUSDT", "SOLUSDT", "TRXUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
VELAS, SESION, MUESTRA = 130, 20, 430
CAMPOS = ("minuto", "activo", "direccion", "probabilidad", "entrada_utc", "precio_entrada", "precio_salida", "resultado")
web = requests.Session()
web.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=len(PARES)))


def pedir(ruta, **q):
    r = web.get(API + ruta, params=q, timeout=5)
    r.raise_for_status()
    return r.json()


def velas(par, minuto):
    """Velas cerradas hasta la que abre en `minuto`; falla si falta alguna."""
    x = [k for k in pedir("klines", symbol=par, interval="1m", limit=VELAS) if k[0] // 1000 <= minuto]
    t = [k[0] // 1000 for k in x]
    if len(x) < 121 or t[-1] != minuto or t != list(range(t[0], minuto + 60, 60)):
        raise ValueError(f"velas incompletas {par}")
    return pd.DataFrame({"activo": par, "from": t, "open": [float(k[1]) for k in x], "max": [float(k[2]) for k in x],
                         "min": [float(k[3]) for k in x], "close": [float(k[4]) for k in x],
                         "volume": [float(k[5]) for k in x], "taker": [float(k[9]) for k in x]})


def probabilidades(v, paquete):
    """Probabilidad de subida en la vela siguiente para cada par de OPERA."""
    v = v.sort_values(["activo", "from"], ignore_index=True)
    X = variables(v)[paquete["columnas"]]
    ult = v.index[(v["from"] == v["from"].max()) & v["activo"].isin(OPERA)]
    return dict(zip(v.loc[ult, "activo"], paquete["modelo"].predict_proba(X.loc[ult])[:, 1]))


def elegir(p):
    """La mas segura si alcanza el umbral; None si no hay senal."""
    par = max(p, key=lambda k: abs(p[k] - .5))
    return (par, "call" if p[par] > .5 else "put", p[par]) if abs(p[par] - .5) >= UMBRAL - .5 else None


def resumen(resultados, pago):
    n = sum(r != "EMPATE" for r in resultados)
    g = sum(r == "GANA" for r in resultados)
    ses = [resultados[i:i + SESION] for i in range(0, len(resultados) - SESION + 1, SESION)]
    neto = [sum({"GANA": pago, "PIERDE": -1.0, "EMPATE": 0.0}[r] for r in s) for s in ses]
    t = f"operaciones={len(resultados)} acierto={100 * g / n if n else 0:.1f}% equilibrio={100 / (1 + pago):.1f}%"
    t += f" | sesiones de {SESION}: {len(ses)}, en ganancia {sum(x > 0 for x in neto)}, resultado {[round(x, 2) for x in neto[-10:]]}"
    if n < MUESTRA:
        return t + f" | MUESTRA INSUFICIENTE ({n}/{MUESTRA})"
    li = g / n - 1.645 * math.sqrt(g / n * (1 - g / n) / n)
    return t + (" | SUPERA EL EQUILIBRIO" if li > 1 / (1 + pago) else " | NO SUPERA EL EQUILIBRIO")


def leer(ruta):
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf8", newline="") as f:
        return [r["resultado"] for r in csv.DictReader(f)]


def anotar(ruta, fila):
    nuevo = not os.path.exists(ruta)
    with open(ruta, "a", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, CAMPOS)
        if nuevo:
            w.writeheader()
        w.writerow(fila)


def ronda(minuto, paquete, ex, desfase=0.0):
    """Evalua la vela que abrio en `minuto`, ya cerrada. Devuelve la operacion simulada o None.

    `desfase` corrige el reloj local con la hora del servidor.
    """
    p = probabilidades(pd.concat(ex.map(lambda k: velas(k, minuto), PARES)), paquete)
    e = elegir(p)
    if e is None:
        print(time.strftime("%H:%M:%S"), "sin senal", {k: round(float(x), 3) for k, x in p.items()}, flush=True)
        return None
    par, direccion, prob = e
    entrada = float(pedir("ticker/price", symbol=par)["price"])
    t = time.time() + desfase
    if t - minuto - 60 > 10:
        print("senal descartada: mas de 10 s de retraso", flush=True)
        return None
    print(time.strftime("%H:%M:%S"), f"SOMBRA {direccion.upper()} {par} p={prob:.3f} precio={entrada} retraso={t - minuto - 60:.1f}s", flush=True)
    time.sleep(max(0, t + 60 - time.time() - desfase))
    salida = float(pedir("ticker/price", symbol=par)["price"])
    lado = np.sign(salida - entrada) * (1 if direccion == "call" else -1)
    return dict(minuto=minuto, activo=par, direccion=direccion, probabilidad=round(float(prob), 4), entrada_utc=round(t, 2),
                precio_entrada=entrada, precio_salida=salida, resultado="GANA" if lado > 0 else "PIERDE" if lado < 0 else "EMPATE")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--minutos", type=int, default=0, help="0 = sin limite")
    a.add_argument("--pago", type=float, default=.85)
    a.add_argument("--resumen", action="store_true")
    a.add_argument("--registro", default=os.path.join(RAIZ, "sombra_cripto_1min.csv"))
    a = a.parse_args()
    if a.resumen:
        return print(resumen(leer(a.registro), a.pago))
    paquete = joblib.load(os.path.join(RAIZ, "modelos_experimentales", "cripto_1min_v1.joblib"))
    fin = time.time() + 60 * a.minutos if a.minutos else math.inf
    print("MODO SOMBRA: sin broker y sin ordenes.", flush=True)
    with ThreadPoolExecutor(len(PARES)) as ex:
        while time.time() < fin:
            desfase = pedir("time")["serverTime"] / 1000 - time.time()
            ahora = time.time() + desfase
            cierre = (int(ahora) // 60 + 1) * 60
            time.sleep(cierre - ahora + .3)
            try:
                op = ronda(cierre - 60, paquete, ex, desfase)
            except (requests.RequestException, ValueError) as e:
                print("minuto omitido:", type(e).__name__, str(e)[:100], flush=True)
                continue
            if op:
                anotar(a.registro, op)
                print(op["resultado"], "|", resumen(leer(a.registro), a.pago), flush=True)


if __name__ == "__main__":
    main()
