"""Modelo confirmado en formato de uso: como mucho una operacion por minuto (la mas segura) y sesiones de 20.

Descriptivo: FINAL ya se abrio con minuto_binario.py. Guarda el modelo ajustado en TRAIN.
"""
import joblib
import numpy as np
import pandas as pd

import minuto_binario as mb

ruta, VALIDA, FINAL, FIN = mb.MERCADO["cripto"]
v = mb.preparar(pd.read_parquet(ruta))
X = mb.variables(v)
tr = v["from"] < VALIDA - 180
m = mb.modelo(X[tr], v.loc[tr, "y"])
joblib.dump({"modelo": m, "columnas": list(X.columns)}, mb.D + "/modelo_1min.joblib")
v = v[v["from"] >= VALIDA].copy()
v["p"] = m.predict_proba(X.loc[v.index])[:, 1]
v["conf"] = (v["p"] - .5).abs()
v["s"] = np.sign(v["p"] - .5)
v[["activo", "from", "p", "y"]].to_parquet(mb.D + "/pred_1min.parquet")
c = v[(v["conf"] >= mb.UMBRAL - .5) & v["y"].notna()]
u = c.sort_values("conf", ascending=False).drop_duplicates("from").sort_values("from")
print("senales por minuto con senal: media %.2f" % (len(c) / len(u)))
for nombre, a, b in (("VALID", VALIDA, FINAL), ("FINAL", FINAL, FIN)):
    x = u[(u["from"] >= a) & (u["from"] < b)]
    print(nombre, "una por minuto:", mb.texto(mb.medir(x, x["s"], a, b)), "operaciones/dia %.0f" % (len(x) / ((b - a) / 86400)))
    for pago in (.70, .75, .80, .85, .90):
        g = (x["s"] * x["y"]).values
        r = np.where(g > 0, pago, np.where(g < 0, -1., 0.))
        k = len(r) // 20
        ses = r[:20 * k].reshape(k, 20).sum(1)
        print(f"   pago {pago:.2f}: por operacion {r.mean():+.4f} sesion media {ses.mean():+.2f} ganadoras {100 * (ses > 0).mean():.1f}% | sesiones {k} racha perdedora max {max((len(q) for q in ''.join('1' if z <= 0 else '0' for z in ses).split('0')), default=0)}")
    mes = pd.to_datetime(x["from"], unit="s").dt.strftime("%Y-%m")
    print("   por mes:", {q: (len(g), round(100 * ((g['s'] * g['y']) > 0).sum() / (g['y'] != 0).sum(), 1)) for q, g in x.groupby(mes)})
