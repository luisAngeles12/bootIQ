"""Descarga velas M1 publicas de futuros USDT-M de Binance y verifica su SHA-256.

Fuente: data.binance.vision (sin clave ni cuenta). Uso: descargar_binance.py 2025-11 2026-11
"""
import concurrent.futures as cf
import hashlib
import io
import os
import sys
import urllib.error
import urllib.request
import zipfile

import pandas as pd

TRABAJO = os.environ["BOOTIQ_TRABAJO"]
BASE = "https://data.binance.vision/data/futures/um/monthly/klines"
# Lista fijada antes de ver resultados: pares grandes y con historia larga.
PARES = ["BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOGE", "LINK", "LTC", "BCH",
         "AVAX", "DOT", "TRX", "UNI", "ATOM", "NEAR", "ETC", "FIL", "AAVE", "XLM"]
COLUMNAS = ["open_time", "open", "high", "low", "close", "volume", "close_time",
            "quote_volume", "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore"]


def leer(url):
    with urllib.request.urlopen(url, timeout=60) as respuesta:
        return respuesta.read()


def bajar(tarea):
    par, mes = tarea
    destino = f"{TRABAJO}/datos/binance/{par}_{mes}.parquet"
    if os.path.exists(destino):
        return "ya"
    url = f"{BASE}/{par}USDT/1m/{par}USDT-1m-{mes}.zip"
    try:
        datos, suma = leer(url), leer(url + ".CHECKSUM").decode().split()[0]
    except urllib.error.HTTPError as error:
        return f"{par} {mes} HTTP {error.code}"
    if hashlib.sha256(datos).hexdigest() != suma:
        return f"{par} {mes} SHA256_DISTINTO"
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        tabla = pd.read_csv(z.open(z.namelist()[0]), header=None, names=COLUMNAS, low_memory=False)
    tabla = tabla[pd.to_numeric(tabla["open_time"], errors="coerce").notna()].astype(float)
    salida = pd.DataFrame({
        "tipo": "futuro", "activo": par + "USDT",
        "from": (tabla["open_time"] // 1000).astype("int64"),
        "open": tabla["open"], "close": tabla["close"], "max": tabla["high"], "min": tabla["low"],
        "volume": tabla["volume"], "quote": tabla["quote_volume"], "trades": tabla["count"],
        "taker": tabla["taker_buy_volume"]})
    salida.to_parquet(destino + ".tmp")
    os.replace(destino + ".tmp", destino)
    return "ok"


if __name__ == "__main__":
    os.makedirs(TRABAJO + "/datos/binance", exist_ok=True)
    meses = [str(m) for m in pd.period_range(sys.argv[1], sys.argv[2], freq="M")]
    with cf.ThreadPoolExecutor(6) as ex:
        res = list(ex.map(bajar, [(p, m) for m in meses for p in PARES]))
    print("correctos", sum(r in ("ok", "ya") for r in res), "de", len(res))
    print([r for r in res if r not in ("ok", "ya")][:10])
