"""Descriptivo: cuanto del resultado de FINAL depende de TRX, y TRX con precio al segundo."""
import numpy as np
import pandas as pd

import minuto_binario as mb

_, VALIDA, FINAL, FIN = mb.MERCADO["cripto"]
u = pd.read_parquet(mb.D + "/pred_1min.parquet")
u = u.assign(s=np.sign(u["p"] - .5), conf=(u["p"] - .5).abs())
u = u[u["conf"] >= mb.UMBRAL - .5]
trx = u["activo"] == "TRXUSDT"
una = lambda x: x.sort_values("conf", ascending=False).drop_duplicates("from").sort_values("from")
for nombre, x in (("todas sin TRX", u[~trx]), ("una por minuto sin TRX", una(u[~trx])), ("solo BTC", u[u["activo"] == "BTCUSDT"]),
                  ("BTC y ETH", u[u["activo"].isin(["BTCUSDT", "ETHUSDT"])]), ("solo TRX", u[trx])):
    for e, a, b in (("VALID", VALIDA, FINAL), ("FINAL", FINAL, FIN)):
        print(f"{nombre:24s} {e}", mb.texto(mb.medir(x, x["s"], a, b)))
for par in ("TRXUSDT", "BTCUSDT"):
    c = pd.concat([pd.read_parquet(f"{mb.D}/seg1/{par}_2026-{m}.parquet").set_index("t")["close"] for m in ("09", "10")])
    x = u[(u["activo"] == par) & (u["from"] >= FINAL) & (u["from"] < mb.T("2026-11-01"))]
    for r in (0, 2, 5, 10):
        t = x["from"].values + 60
        j = x.assign(y=np.sign(c.reindex(t + 59).values - c.reindex(t - 1 + r).values))
        print(f"{par} segundo a segundo, retraso {r:2d}s", mb.texto(mb.medir(j, j["s"], 0, 2 * 10 ** 9)), "empates %.0f%%" % (100 * (j["y"] == 0).mean()))
