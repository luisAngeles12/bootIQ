"""Agrupa las velas M1 de Binance en marcos de 1, 5, 15 y 60 min.

El bot exige velas separadas 60 s, asi que `from` guarda un tiempo virtual
(numero de vela * 60) y `real` la hora UTC de apertura. Solo barras completas.
"""
import glob
import os

import pandas as pd

TRABAJO = os.environ["BOOTIQ_TRABAJO"]
d = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(TRABAJO + "/datos/binance/*.parquet"))
               if os.path.basename(f)[0].isupper()], ignore_index=True)
d = d.drop_duplicates(["activo", "from"]).sort_values(["activo", "from"])
malas = (d["max"] < d[["open", "close"]].max(axis=1)) | (d["min"] > d[["open", "close"]].min(axis=1)) | (d["min"] <= 0)
print("velas M1", len(d), "pares", d["activo"].nunique(), "invalidas", int(malas.sum()))
print(pd.to_datetime(d["from"].min(), unit="s"), pd.to_datetime(d["from"].max(), unit="s"))
d = d[~malas]
for minutos in (1, 5, 15, 60):
    s = minutos * 60
    g = d.assign(barra=d["from"] // s).groupby(["activo", "barra"], sort=True)
    b = g.agg(tipo=("tipo", "first"), open=("open", "first"), close=("close", "last"), max=("max", "max"),
              min=("min", "min"), volume=("volume", "sum"), quote=("quote", "sum"), trades=("trades", "sum"),
              taker=("taker", "sum"), n=("open", "size")).reset_index() if minutos > 1 else \
        d.assign(barra=d["from"] // s, n=1).reset_index(drop=True)
    total = len(b)
    b = b[b["n"] == minutos].copy()
    b["real"] = b["barra"] * s
    b["from"] = b["barra"] * 60
    b = b.drop(columns=["barra", "n"]).sort_values(["from", "activo"])
    b.to_parquet(f"{TRABAJO}/datos/binance_{minutos}m.parquet", row_group_size=200000)
    print(minutos, "min: barras", len(b), "incompletas descartadas", total - len(b))
