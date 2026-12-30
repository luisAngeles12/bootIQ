"""Descriptivo: configuracion de sombra_cripto_1min.py (BTC y ETH, una operacion por minuto)."""
import numpy as np
import pandas as pd

import minuto_binario as mb

_, VALIDA, FINAL, FIN = mb.MERCADO["cripto"]
u = pd.read_parquet(mb.D + "/pred_1min.parquet")
u = u[u["activo"].isin(["BTCUSDT", "ETHUSDT"])].assign(s=lambda x: np.sign(x["p"] - .5), conf=lambda x: (x["p"] - .5).abs())
u = u[u["conf"] >= mb.UMBRAL - .5].sort_values("conf", ascending=False).drop_duplicates("from").sort_values("from")
for e, a, b in (("VALID", VALIDA, FINAL), ("FINAL", FINAL, FIN)):
    x = u[(u["from"] >= a) & (u["from"] < b)]
    for pago in (.80, .85):
        mb.PAGO = pago
        print(e, f"pago {pago}", mb.texto(mb.medir(x, x["s"], a, b)), "por dia %.0f" % (len(x) * 86400 / (b - a)))
mb.PAGO = .85
c = {k: pd.concat([pd.read_parquet(f"{mb.D}/seg1/{k}_2026-{m}.parquet").set_index("t")["close"] for m in ("09", "10")]) for k in ("BTCUSDT", "ETHUSDT")}
x = u[(u["from"] >= FINAL) & (u["from"] < mb.T("2026-11-01"))]
P = lambda t: np.where(x["activo"] == "BTCUSDT", c["BTCUSDT"].reindex(t).values, c["ETHUSDT"].reindex(t).values)
for r in (0, 2, 5, 10):
    t = x["from"].values + 60
    j = x.assign(y=np.sign(P(t + 59 + r) - P(t - 1 + r)))
    print(f"FINAL sep-oct al segundo, retraso {r:2d}s, salida 60 s", mb.texto(mb.medir(j, j["s"], 0, 2 * 10 ** 9)))
