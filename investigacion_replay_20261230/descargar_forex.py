"""Velas M1 bid de HistData (publicas, sin cuenta). Reanudable. Uso: descargar_forex.py

Formato: hora EST fija (UTC-5), sin volumen.
"""
import io
import os
import re
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

D = os.environ["BOOTIQ_TRABAJO"] + "/datos/forex"
PARES = ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "EURJPY")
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


def unir():
    partes = []
    for n in sorted(os.listdir(D)):
        if n.endswith(".zip"):
            z = zipfile.ZipFile(f"{D}/{n}")
            x = pd.read_csv(z.open(next(k for k in z.namelist() if k.endswith(".csv"))), sep=";", header=None,
                            names=["f", "open", "max", "min", "close", "volume"])
            x["from"] = pd.to_datetime(x.pop("f"), format="%Y%m%d %H%M%S").astype("datetime64[s]").astype("int64") + 5 * 3600
            partes.append(x.assign(activo=n[:6]))
    v = pd.concat(partes, ignore_index=True).drop_duplicates(["activo", "from"])
    v.to_parquet(D + "/m1.parquet")
    print(len(v), v.groupby("activo")["from"].agg(["size", "min", "max"]).to_string())


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    tareas = [(p, k) for p in PARES for k in ["2025"] + [f"2026/{m}" for m in range(1, 12)]]
    with ThreadPoolExecutor(6) as ex:
        r = pd.Series(list(ex.map(bajar, tareas)))
    print(r.value_counts().to_dict(), flush=True)
    unir()
