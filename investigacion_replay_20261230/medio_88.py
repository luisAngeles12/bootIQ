"""Control 4 de PROTOCOLO_BINARIAS_88_20261230.md: mismas senales, resultado con precio medio (bid + ask) por tick.

Uso: medio_88.py bajar 2026                  ticks de HistData de esos anos
     medio_88.py ACTIVO CLAVE,...            resultado con bid y con precio medio, entrando 0, 2 y 5 segundos tarde
     medio_88.py ACTIVO CLAVE,... --atras N  PROTOCOLO_CONFIRMACION_EURGBP_20261230.md: 2023 y 2024, 5 % entre N
"""
import os
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import buscar_88 as b
import descargar_forex as df

ACTIVOS = ("EURGBP", "GBPJPY")
D = df.D + "/ticks"


def bajar(anos):
    os.makedirs(D, exist_ok=True)
    df.D, original = D, df.urllib.request.Request
    df.urllib.request.Request = lambda u, *a, **k: original(u.replace("1-minute-bar-quotes", "tick-data-quotes"), *a, **k)
    with ThreadPoolExecutor(8) as ex:
        print(pd.Series(list(ex.map(df.bajar, [(a, f"{n}/{m}") for a in ACTIVOS for n in anos for m in range(1, 12 if n == "2026" else 13)]))).value_counts().to_string())


def ticks(activo, ano, mes):
    z = zipfile.ZipFile(f"{D}/{activo}_{ano}-{mes}.zip")
    x = pd.read_csv(z.open(next(k for k in z.namelist() if k.endswith(".csv"))), header=None, names=["f", "bid", "ask", "v"])
    t = pd.to_datetime(x["f"], format="%Y%m%d %H%M%S%f").astype("datetime64[ms]").astype("int64").values / 1000 + 5 * 3600
    return t, x["bid"].values, (x["bid"].values + x["ask"].values) / 2


def precio(t, p, cuando):
    """Ultimo precio conocido en ese instante; NaN si tiene mas de 30 segundos."""
    k = np.searchsorted(t, cuando, side="right") - 1
    return np.where((k >= 0) & (cuando - t[np.maximum(k, 0)] <= 30), p[np.maximum(k, 0)], np.nan)


if __name__ == "__main__":
    if sys.argv[1] == "bajar":
        bajar(sys.argv[2:])
        sys.exit()
    activo, claves = sys.argv[1], sys.argv[2].split(",")
    atras = "--atras" in sys.argv
    ENE23, ENE24 = b.bi.T("2023-01-01"), b.bi.T("2024-01-01")
    t, c, o = b.cargar(activo, b.VALIDA, ENE23) if atras else b.cargar(activo, b.FIN)
    tramos = ((ENE23, b.INICIO), (ENE23, ENE24), (ENE24, b.INICIO)) if atras else ((b.VALIDA, b.FINAL), (b.FINAL, b.FIN))
    alfa = .05 / int(sys.argv[4]) if atras else .05
    m = b.movimientos(c, activo)
    partes = [ticks(activo, n, k) for n in ((2023, 2024) if atras else (2026,)) for k in range(1, 13 if atras else 12)]
    tt, bid, medio = (np.concatenate(x) for x in zip(*partes))
    orden = np.argsort(tt, kind="stable")
    tt, bid, medio = tt[orden], bid[orden], medio[orden]
    for vence in sorted({int(re.search(r":(\d)m:", k)[1]) for k in claves}):
        y = b.resultados(t, c[activo], o, vence)
        s = {f"{activo}:{vence}m:{k}": x for k, *x in b.senales(t, m, c[activo], y)}
        for clave in claves:
            k, lado = clave.rsplit(":", 1)
            if k not in s:
                continue
            i, d = s[k]
            d = d if lado == "favor" else -d
            for nombre, p in (("bid", bid), ("medio", medio)):
                for tarde in (0, 2, 5):
                    ini = t + 60 + tarde
                    r = np.sign(np.round(precio(tt, p, ini + 60 * vence) - precio(tt, p, ini), 8))
                    r[~np.isfinite(y)] = np.nan
                    f = [b.medir(t, r, i, d, x, z, alfa) for x, z in tramos]
                    print(f"{clave} {nombre:5s} +{tarde}s", " | ".join("n=%d %.2f li=%.2f" % x for x in f), flush=True)
