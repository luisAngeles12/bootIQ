"""PROTOCOLO_BOT_ORIGINAL_BINARIAS_20261230.md: bot original a 1 minuto en binarias reales.

Uso: bot_binarias.py preparar | correr [PROCESOS] [CADA_DIAS] | evaluar
"""
import glob
import os
import pickle
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

W = os.environ["BOOTIQ_TRABAJO"]
F, S = W + "/datos/forex/", W + "/datos/replay/bot_real"
IQ = {"EURGBP": "EURGBP", "EURJPY": "EURJPY", "EURUSD": "EURUSD", "GBPCAD": "GBPCAD", "GBPJPY": "GBPJPY", "GBPUSD": "GBPUSD",
      "NZDUSD": "NZDUSD", "USDJPY": "USDJPY", "XAUUSD": "XAUUSD", "XAGUSD": "XAGUSD", "BCOUSD": "UKOUSD",
      "FRXEUR": "FRANCE40", "GRXEUR": "GERMANY30", "HKXHKD": "HONGKONG33", "JPXJPY": "JAPAN225", "UKXGBP": "UK100",
      "NSXUSD": "USNDAQ100", "SPXUSD": "USSPX500"}
T = lambda s: int(pd.Timestamp(s).timestamp())
INI, VALIDA, FINAL = T("2025-01-01"), T("2026-01-01"), T("2026-07-01")


def rellenar(g):
    """Completa huecos de hasta 5 minutos con la ultima cotizacion; `real` marca las velas verdaderas."""
    g = g.set_index("from").sort_index()
    x = g.reindex(np.arange(g.index[0], g.index[-1] + 60, 60))
    x["real"] = x["close"].notna()
    x["close"] = x["close"].ffill(limit=5)
    for c in ("open", "max", "min"):
        x[c] = x[c].fillna(x["close"])
    return x[x["close"].notna()].reset_index(names="from")


def preparar():
    v = pd.concat([pd.read_parquet(F + g + ".parquet", filters=[("from", ">=", INI - 86400), ("from", "<", FINAL)])
                   for g in ("forex", "materias", "indices")])
    p = [rellenar(g.drop(columns="activo")).assign(activo=IQ[a], tipo="turbo", volume=0.0) for a, g in v.groupby("activo") if a in IQ]
    v = pd.concat(p, ignore_index=True).sort_values(["from", "activo"])
    v.to_parquet(F + "bot.parquet", row_group_size=200000)
    print(len(v), "velas;", v["activo"].nunique(), "activos; rellenadas %.1f%%" % (100 * (~v["real"]).mean()))


def tarea(c):
    salida = f"{S}/{c}.pkl"
    if os.path.exists(salida):
        return ""
    r = subprocess.run([sys.executable, W + "/repo/replay_operativo_offline_v1.py", F + "bot.parquet", salida, str(c), str(c + 21600), "5"],
                       cwd=W + "/run", capture_output=True, text=True, encoding="utf8", errors="replace",
                       env=dict(os.environ, BOOTIQ_RUTA_APRENDIZAJE="SIN_MEMORIA.csv", OMP_NUM_THREADS="1", PYTHONIOENCODING="utf8"))
    return "" if r.returncode == 0 else f"{c}: {r.stderr[-300:]}"


def correr(procesos=3, cada=4):
    os.makedirs(S, exist_ok=True)
    dias = [int(d.timestamp()) for d in pd.date_range("2025-01-02", "2026-06-29", freq="B", tz="UTC")][::cada]
    tramos = [d + 3600 * (6 if i % 2 else 12) for i, d in enumerate(dias)]
    t0 = time.time()
    with ThreadPoolExecutor(procesos) as ex:
        e = [x for x in ex.map(tarea, tramos) if x]
    print("tramos", len(tramos), "errores", len(e), "seg", round(time.time() - t0), e[:2])


def evaluar():
    import minuto_binario as mb
    v = mb.preparar(pd.read_parquet(F + "bot.parquet", columns=["activo", "from", "open", "close", "real"]))
    v["y"] = v["y"].where(v.groupby("activo")["real"].shift(-1) == True)  # noqa: E712
    v = v[["activo", "from", "y"]]
    cand, gan = [], []
    for f in glob.glob(S + "/*.pkl"):
        with open(f, "rb") as a:
            d = pickle.load(a)
        cand += [(x[0], x[1], x[2], x[3], x[5]) for x in d["candidatas"]]
        gan += [(r["activo"], int(float(r["fecha_senal"])) - 60, r["patron"], r["direccion"], "") for r in d["registros"]]
    n = 0
    for nombre, filas in (("candidatas", cand), ("GANADORA DEL RANKING", gan)):
        c = pd.DataFrame(filas, columns=["activo", "from", "patron", "dir", "cerebro"]).merge(v, on=["activo", "from"])
        if nombre == "candidatas":
            print("Cerebro:", c["cerebro"].value_counts().to_dict())
        for patron, x in [("TODAS", c)] + list(c.groupby("patron")):
            for lado, k in (("", 1), (" (contraria)", -1)):
                s = pd.Series(np.where(x["dir"] == "call", k, -k), x.index)
                a, b = mb.medir(x, s, 0, VALIDA), mb.medir(x, s, VALIDA, FINAL)
                ok = min(a["n"], b["n"]) >= 430 and a["wr"] > mb.EQUILIBRIO and b["li"] > mb.EQUILIBRIO
                n += ok
                print(f"{nombre} | {patron}{lado} | 2025 {mb.texto(a)} | 2026 {mb.texto(b)}{' << AVANZA' if ok else ''}")
    print("avanzan:", n)


if __name__ == "__main__":
    {"preparar": preparar, "correr": lambda: correr(*map(int, sys.argv[2:])), "evaluar": evaluar}[sys.argv[1]]()
