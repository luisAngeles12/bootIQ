"""Velas M1 bid de HistData (publicas, sin cuenta). Reanudable.

Uso: descargar_forex.py         seis pares, 2025-2026 (m1.parquet)
     descargar_forex.py amplio  forex, materias e indices, 2023-2026 (un parquet por grupo)

Formato: hora EST fija (UTC-5), sin volumen.
"""
import io
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

D = os.environ["BOOTIQ_TRABAJO"] + "/datos/forex"
PARES = ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "EURJPY")
GRUPOS = {
    "forex": PARES + ("EURGBP", "EURCHF", "GBPJPY", "USDCHF", "NZDUSD", "EURCAD", "GBPCAD", "GBPCHF", "CADCHF"),
    "materias": ("XAUUSD", "XAGUSD", "WTIUSD", "BCOUSD"),
    "indices": ("SPXUSD", "NSXUSD", "GRXEUR", "UKXGBP", "FRXEUR", "JPXJPY", "HKXHKD", "ETXEUR"),
}
WEB = "https://www.histdata.com"
AGENTE = {"User-Agent": "Mozilla/5.0"}


def bajar(a):
    par, periodo = a
    ruta = f"{D}/{par}_{periodo.replace('/', '-')}.zip"
    if os.path.exists(ruta):
        return "ya"
    pagina = f"{WEB}/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/{par.lower()}/{periodo}"
    for intento in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(pagina, headers=AGENTE), timeout=60) as r:
                h = r.read().decode("utf8", "replace")
            campos = {n: re.search(rf'name="{n}"[^>]*value="([^"]*)"', h).group(1)
                      for n in ("tk", "date", "datemonth", "platform", "timeframe", "fxpair")}
            q = urllib.request.Request(WEB + "/get.php", urllib.parse.urlencode(campos).encode(), {**AGENTE, "Referer": pagina})
            with urllib.request.urlopen(q, timeout=120) as r:
                b = r.read()
            if zipfile.ZipFile(io.BytesIO(b)).testzip():
                raise ValueError("zip")
            with open(ruta + ".tmp", "wb") as f:
                f.write(b)
            os.replace(ruta + ".tmp", ruta)
            return "ok"
        except Exception as e:
            error = f"ERROR {par} {periodo} {type(e).__name__}: {str(e)[:80]}"
            time.sleep(3 * (intento + 1))
    return error


def unir(pares=PARES, salida="m1", desde="2025"):
    partes = []
    for n in sorted(os.listdir(D)):
        if n.endswith(".zip") and n[:6] in pares and n[7:11] >= desde:
            z = zipfile.ZipFile(f"{D}/{n}")
            x = pd.read_csv(z.open(next(k for k in z.namelist() if k.endswith(".csv"))), sep=";", header=None,
                            names=["f", "open", "max", "min", "close", "volume"])
            x["from"] = pd.to_datetime(x.pop("f"), format="%Y%m%d %H%M%S").astype("datetime64[s]").astype("int64") + 5 * 3600
            partes.append(x.assign(activo=n[:6]))
    v = pd.concat(partes, ignore_index=True).drop_duplicates(["activo", "from"])
    v.to_parquet(f"{D}/{salida}.parquet")
    print(len(v), v.groupby("activo")["from"].agg(["size", "min", "max"]).to_string())


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    amplio = sys.argv[1:] == ["amplio"]
    pares = [p for g in GRUPOS.values() for p in g] if amplio else PARES
    anos = ["2023", "2024", "2025"] if amplio else ["2025"]
    tareas = [(p, k) for k in anos + [f"2026/{m}" for m in range(1, 12)] for p in pares]
    with ThreadPoolExecutor(12) as ex:
        r = pd.Series(list(ex.map(bajar, tareas)))
    print(r.value_counts().to_string(), flush=True)
    if amplio:
        for g, ps in GRUPOS.items():
            unir(ps, g, "2023")
    else:
        unir()
