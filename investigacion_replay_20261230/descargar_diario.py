"""Descarga velas de 4 h y financiacion de TODOS los futuros USDT-M de Binance.

Incluye pares ya retirados, para no elegir solo a los supervivientes. Fuente publica
sin clave; la integridad se comprueba con el CRC del zip.
Uso: descargar_diario.py listar | velas | financiacion
"""
import concurrent.futures as cf
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile

import pandas as pd

D = os.environ["BOOTIQ_TRABAJO"] + "/datos/diario"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
RAIZ = "data/futures/um/monthly/"


def leer(url, intentos=3):
    for i in range(intentos):
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                return r.read()
        except Exception:
            if i == intentos - 1:
                raise
            time.sleep(1 + i)


def listar(prefijo, etiqueta):
    fuera, marca = [], ""
    while True:
        q = urllib.parse.urlencode({"delimiter": "/", "prefix": prefijo, "marker": marca})
        x = leer(f"{S3}?{q}").decode()
        nuevos = re.findall(etiqueta, x)
        fuera += nuevos
        if "<IsTruncated>true" not in x or not nuevos:
            return fuera
        marca = nuevos[-1]


def simbolos():
    s = [p.split("/")[-2] for p in listar(RAIZ + "klines/", r"<CommonPrefixes><Prefix>([^<]+)</Prefix>")]
    return sorted(x for x in s if re.fullmatch(r"[A-Z0-9]+USDT", x))


def archivos(sim, clase):
    ruta = f"{RAIZ}klines/{sim}/4h/" if clase == "velas" else f"{RAIZ}fundingRate/{sim}/"
    return [k for k in listar(ruta, r"<Key>([^<]+\.zip)</Key>")]


def bajar(sim, clase):
    destino = f"{D}/{clase}/{sim}.parquet"
    if os.path.exists(destino):
        return "ya"
    try:
        partes = []
        for clave in archivos(sim, clase):
            with zipfile.ZipFile(io.BytesIO(leer("https://data.binance.vision/" + urllib.parse.quote(clave)))) as z:
                t = pd.read_csv(z.open(z.namelist()[0]), header=None, low_memory=False)
            partes.append(t[pd.to_numeric(t[0], errors="coerce").notna()].astype(str))
        if not partes:
            return "vacio"
        t = pd.concat(partes)
        if clase == "velas":
            t = t.iloc[:, [0, 1, 2, 3, 4, 7]].astype(float)
            t.columns = ["t", "open", "max", "min", "close", "quote"]
        else:
            t = t.iloc[:, [0, 2]].astype(float)
            t.columns = ["t", "tasa"]
        t["t"] = (t["t"] // 1000).astype("int64")
        t["activo"] = sim
        t.drop_duplicates("t").sort_values("t").to_parquet(destino + ".tmp")
        os.replace(destino + ".tmp", destino)
        return "ok"
    except Exception as e:
        return f"ERROR {sim} {type(e).__name__} {str(e)[:80]}"


if __name__ == "__main__":
    modo = sys.argv[1]
    os.makedirs(D, exist_ok=True)
    if modo == "listar":
        s = simbolos()
        json.dump(s, open(D + "/simbolos.json", "w"))
        print("simbolos", len(s), s[:3], s[-3:])
        for p in ("BTCUSDT", s[len(s) // 2]):
            print(p, len(archivos(p, "velas")), len(archivos(p, "financiacion")))
    else:
        os.makedirs(f"{D}/{modo}", exist_ok=True)
        s = json.load(open(D + "/simbolos.json"))
        with cf.ThreadPoolExecutor(40) as ex:
            r = list(ex.map(lambda x: bajar(x, modo), s))
        print(modo, {k: r.count(k) for k in ("ok", "ya", "vacio")}, [x for x in r if x.startswith("ERROR")][:5])
