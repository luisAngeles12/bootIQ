"""Modelo con precio, volumen y flujo comprador en mercado real. Uso: modelo_binance.py MINUTOS

TRAIN se juzga con prediccion cruzada por meses; VALIDACION con el ajuste en TRAIN.
Se opera solo si |retorno previsto| supera el umbral, fijado como el coste (10 pb)
y tambien el 5% de previsiones mas fuertes (corte calculado en TRAIN).
"""
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

TRABAJO = os.environ["BOOTIQ_TRABAJO"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from evaluar_binance import FINAL, VALIDA, resumen, salidas

MIN = int(sys.argv[1])
HS = (1, 4, 24)
b = pd.read_parquet(f"{TRABAJO}/datos/binance_{MIN}m.parquet", filters=[("real", "<", int(FINAL))])
b = salidas(b, HS)
g = b.groupby("activo")
r = np.log(b["close"]).groupby(b["activo"]).diff()
sd = r.groupby(b["activo"]).transform(lambda s: s.rolling(96).std())
X = {"sd": sd, "hora": b["real"] // 3600 % 24, "dia": b["real"] // 86400 % 7}
lc = np.log(b["close"])
for k in (1, 2, 4, 8, 24, 96, 168):
    X[f"mv{k}"] = lc.groupby(b["activo"]).diff(k) / sd / np.sqrt(k)
    X[f"mkt{k}"] = X[f"mv{k}"].groupby(b["from"]).transform("mean")
des = 2 * b["taker"] / b["volume"].replace(0, np.nan) - 1
lq = np.log(b["quote"].replace(0, np.nan))
for k in (1, 4, 24):
    X[f"flujo{k}"] = des.groupby(b["activo"]).transform(lambda s: s.rolling(k).mean())
    X[f"vol{k}"] = lq.groupby(b["activo"]).transform(lambda s: s.rolling(k).mean() - s.rolling(168).mean())
X["tam"] = np.log(b["quote"] / b["trades"].replace(0, np.nan)).groupby(b["activo"]).transform(lambda s: s - s.rolling(168).mean())
rango = (b["max"] - b["min"]).replace(0, np.nan)
X["pos"] = (b["close"] - b["min"]) / rango
X["cuerpo"] = (b["close"] - b["open"]) / rango
X = pd.DataFrame(X).astype("float32")
listo = sd.notna() & X["mv168"].notna()
mes = pd.to_datetime(b["real"], unit="s").dt.strftime("%Y-%m")
print(f"=== modelo {MIN} min, filas {int(listo.sum())}, variables {X.shape[1]}")
for h in HS:
    fin = b["real"] + 60 * MIN * (h + 1)
    ok = listo & b[f"r{h}"].notna()
    tr, va = ok & (fin < VALIDA), ok & (b["real"] >= VALIDA) & (fin < FINAL)
    y = b[f"r{h}"]
    tope = y[tr].abs().quantile(.995)
    nuevo = lambda: HistGradientBoostingRegressor(max_iter=150, learning_rate=.04, max_leaf_nodes=15,
                                                  min_samples_leaf=500, l2_regularization=10, random_state=0)
    ptr = pd.Series(np.nan, index=b.index)
    for m in sorted(mes[tr].unique()):
        fuera = tr & (mes == m)
        ini, ult = b.loc[fuera, "real"].min(), b.loc[fuera, "real"].max()
        margen = 60 * MIN * (h + 1)
        dentro = tr & ((b["real"] < ini - margen) | (b["real"] > ult + margen))
        ptr[fuera] = nuevo().fit(X[dentro], y[dentro].clip(-tope, tope)).predict(X[fuera])
    pva = pd.Series(nuevo().fit(X[tr], y[tr].clip(-tope, tope)).predict(X[va]), index=b.index[va])
    corte = ptr[tr].abs().quantile(.95)
    print(f"h={h} IC(rango) TRAIN cruzado {ptr[tr].corr(y[tr], method='spearman'):+.4f} VALID {pva.corr(y[va], method='spearman'):+.4f}")
    for nombre, u in (("previsto>10pb", 10), ("5% mas fuerte", corte)):
        sal = []
        for et, p in (("TRAIN", ptr[tr]), ("VALID", pva)):
            q = p[p.abs() > u]
            bruto = (np.sign(q) * y[q.index]).values
            dia = (b.loc[q.index, "real"] // 86400).values
            m10, t, w = resumen(bruto, dia, 10)
            sal.append((len(q), m10, t))
            print(f"   {nombre} {et} n={len(q):6d} bruto={bruto.mean() if len(q) else float('nan'):+6.2f} neto10={m10:+6.2f} t={t:+5.1f} gana={w:4.1f}% neto4={resumen(bruto, dia, 4)[0]:+6.2f}")
        if sal[0][1] > 0 and sal[1][1] > 0 and sal[1][2] >= 2 and sal[1][0] >= 430:
            print("   << PASA")
