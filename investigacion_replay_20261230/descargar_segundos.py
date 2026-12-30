"""Velas de 1 segundo de Binance (spot, publicas) con SHA-256 comprobado. Uso: descargar_segundos.py AAAA-MM ..."""
import hashlib
import io
import os
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

D = os.environ["BOOTIQ_TRABAJO"] + "/datos/seg1"
PARES = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "DOGEUSDT")


def bajar(a):
    par, mes = a
    ruta = f"{D}/{par}_{mes}.parquet"
    if os.path.exists(ruta):
        return "ya"
    u = f"https://data.binance.vision/data/spot/monthly/klines/{par}/1s/{par}-1s-{mes}.zip"
    b = urllib.request.urlopen(u, timeout=120).read()
    if hashlib.sha256(b).hexdigest() != urllib.request.urlopen(u + ".CHECKSUM", timeout=60).read().split()[0].decode():
        raise ValueError("SHA-256 distinto: " + u)
    z = zipfile.ZipFile(io.BytesIO(b))
    x = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 4], names=["t", "open", "close"])
    x["t"] //= 10 ** (len(str(x["t"].iloc[0])) - 10)
    x.to_parquet(ruta + ".tmp")
    os.replace(ruta + ".tmp", ruta)
    return len(x)


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        print(list(ex.map(bajar, [(p, m) for m in sys.argv[1:] for p in PARES])))
