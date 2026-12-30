"""Descriptivo: modelo en FINAL (sep-oct 2026) con precio al segundo, una operacion por minuto, seis monedas."""
import numpy as np
import pandas as pd

import minuto_binario as mb

A, B = mb.T("2026-09-01"), mb.T("2026-11-01")
u = pd.read_parquet(mb.D + "/pred_1min.parquet")
u = u[(u["from"] >= A) & (u["from"] < B)].assign(s=lambda x: np.sign(x["p"] - .5), conf=lambda x: (x["p"] - .5).abs())
u = u[u["conf"] >= mb.UMBRAL - .5]
print("aciertos por moneda (vela):", {k: (len(g), round(100 * (g["s"] == g["y"]).sum() / (g["y"].abs() == 1).sum(), 1)) for k, g in u.groupby("activo")})
pares = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "DOGEUSDT")
c = {k: pd.concat([pd.read_parquet(f"{mb.D}/seg1/{k}_2026-{m}.parquet").set_index("t")["close"] for m in ("09", "10")]) for k in pares}
u = u[u["activo"].isin(pares)].sort_values("conf", ascending=False).drop_duplicates("from").sort_values("from")
t0 = u["from"].values + 60
P = lambda t: np.array([0.0]) if not len(t) else np.select([u["activo"].values == k for k in pares], [c[k].reindex(t).values for k in pares], np.nan)
for r in (0, 1, 2, 3, 5, 10, 20):
    for nombre, fin in (("fin del minuto", 59), ("60 s", 59 + r)):
        j = u.assign(y=np.sign(P(t0 + fin) - P(t0 - 1 + r)))
        print(f"retraso {r:2d}s salida {nombre:15s}", mb.texto(mb.medir(j, j["s"], A, B)))
