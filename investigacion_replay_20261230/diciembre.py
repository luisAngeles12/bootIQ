"""PROTOCOLO_DICIEMBRE_1MIN_20261230.md. Descarga (reanudable) y mide con el modelo congelado."""
import hashlib
import io
import os
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import joblib
import numpy as np
import pandas as pd

import minuto_binario as mb

D = mb.D + "/diciembre"
os.makedirs(D, exist_ok=True)
AQUI = os.path.dirname(os.path.abspath(__file__))
PARES = ("AAVEUSDT", "ADAUSDT", "ATOMUSDT", "AVAXUSDT", "BCHUSDT", "BNBUSDT", "BTCUSDT", "DOGEUSDT", "DOTUSDT", "ETCUSDT",
         "ETHUSDT", "FILUSDT", "LINKUSDT", "LTCUSDT", "NEARUSDT", "SOLUSDT", "TRXUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
DIAS = [f"{d:%Y-%m-%d}" for d in pd.date_range("2026-11-30", "2026-12-29")]


def bajar(a):
    base, par, marco, dia = a
    ruta = f"{D}/{par}_{marco}_{dia}.parquet"
    if not os.path.exists(ruta):
        u = f"https://data.binance.vision/data/{base}/daily/klines/{par}/{marco}/{par}-{marco}-{dia}.zip"
        for intento in range(3):
            try:
                b = urllib.request.urlopen(u, timeout=60).read()
                h = urllib.request.urlopen(u + ".CHECKSUM", timeout=60).read().split()[0].decode()
                break
            except Exception as e:
                if intento == 2:
                    return f"{par} {marco} {dia} {e}"
        if hashlib.sha256(b).hexdigest() != h:
            return "SHA " + u
        z = zipfile.ZipFile(io.BytesIO(b))
        x = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4, 5, 9],
                        names=["from", "open", "max", "min", "close", "volume", "taker"], low_memory=False)
        x = x[x["from"] != "open_time"].astype(float)
        x["from"] = (x["from"] // 10 ** (len(str(int(x["from"].iloc[0]))) - 10)).astype("int64")
        x.assign(activo=par).to_parquet(ruta + ".tmp")
        os.replace(ruta + ".tmp", ruta)
    return None


if __name__ == "__main__":
    tareas = [("futures/um", p, "1m", d) for p in PARES for d in DIAS] + [("spot", p, "1s", d) for p in ("BTCUSDT", "ETHUSDT") for d in DIAS]
    with ThreadPoolExecutor(24) as ex:
        print("fallos:", [r for r in ex.map(bajar, tareas) if r])
    lee = lambda p, m: pd.concat([pd.read_parquet(f"{D}/{p}_{m}_{d}.parquet") for d in DIAS])
    v = mb.preparar(pd.concat([lee(p, "1m") for p in PARES]))
    k = joblib.load(AQUI + "/../modelos_experimentales/cripto_1min_v1.joblib")
    v["p"] = k["modelo"].predict_proba(mb.variables(v)[k["columnas"]])[:, 1]
    A, B = mb.T("2026-12-01"), mb.T("2026-12-30")
    print("velas", len(v), "huecos", int((v.groupby("activo")["from"].diff() > 60).sum()))
    u = v[v["activo"].isin(["BTCUSDT", "ETHUSDT"]) & (v["from"] >= A)].assign(s=lambda x: np.sign(x["p"] - .5), conf=lambda x: (x["p"] - .5).abs())
    u = u[u["conf"] >= mb.UMBRAL - .5]
    c = {p: lee(p, "1s").set_index("from")["close"] for p in ("BTCUSDT", "ETHUSDT")}
    mb.PAGO = .80
    for nombre, x in (("ETH (principal)", u[u["activo"] == "ETHUSDT"]), ("BTC", u[u["activo"] == "BTCUSDT"]),
                      ("BTC+ETH una por minuto", u.sort_values("conf", ascending=False).drop_duplicates("from"))):
        x = x.sort_values("from")
        t = x["from"].values + 60
        P = lambda t: np.where(x["activo"] == "BTCUSDT", c["BTCUSDT"].reindex(t).values, c["ETHUSDT"].reindex(t).values)
        print(f"{nombre:24s} vela       ", mb.texto(mb.medir(x, x["s"], A, B)))
        for r in (0, 2, 5, 10):
            j = x.assign(y=np.sign(P(t + 59 + r) - P(t - 1 + r)))
            print(f"{nombre:24s} retraso {r:2d}s", mb.texto(mb.medir(j, j["s"], A, B)))
