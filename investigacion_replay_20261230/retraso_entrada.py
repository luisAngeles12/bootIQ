"""Efecto del retraso de entrada en las senales de cripto que pasaron. Uso: retraso_entrada.py

Precio de Binance al segundo (julio y agosto de 2026, dentro de VALIDACION). La vela cierra en el
segundo 0; se entra al precio vigente tras `r` segundos y se sale al final del minuto o a los 60 s.
"""
import glob

import numpy as np
import pandas as pd

import minuto_binario as mb

A = mb.T("2026-07-01")
ruta, VALIDA, FINAL, _ = mb.MERCADO["cripto"]
v = mb.preparar(pd.read_parquet(ruta, filters=[("from", "<", FINAL)]))
p = mb.senal_modelo(v, mb.variables(v), VALIDA)
senales = {"vela_3sd_contra": mb.reglas(v)["vela_3sd_contra"],
           "modelo": (p >= mb.UMBRAL).astype(int) - (p <= 1 - mb.UMBRAL).astype(int)}
q = v["from"] >= A
base = v.loc[q, ["activo", "from"]].assign(**{k: s[q] for k, s in senales.items()})
base.to_parquet(mb.D + "/seg1/senales.parquet")
precio = {}
for f in glob.glob(mb.D + "/seg1/*_2026-0[78].parquet"):
    x = pd.read_parquet(f)
    precio.setdefault(f.replace("\\", "/").split("/")[-1].split("_")[0], []).append(x.set_index("t")["close"])
precio = {k: pd.concat(x).sort_index() for k, x in precio.items()}
for nombre in senales:
    for salida in ("fin del minuto", "60 s"):
        for r in (0, 1, 2, 3, 5, 10):
            partes = []
            for par, c in precio.items():
                g = base[(base["activo"] == par) & (base[nombre] != 0)]
                t0 = g["from"].values + 60
                # c[t] = ultimo precio del segundo t; en t0-1 cierra la vela de la senal
                ent = c.reindex(t0 - 1 + r).values
                sal = c.reindex(t0 + 59 + (r if salida == "60 s" else 0)).values
                y = np.where(np.isnan(ent) | np.isnan(sal), np.nan, np.sign(sal - ent))
                partes.append(pd.DataFrame({"from": g["from"].values, "y": y, "s": g[nombre].values}))
            j = pd.concat(partes, ignore_index=True)
            print(f"{nombre:16s} salida {salida:15s} retraso {r:2d}s", mb.texto(mb.medir(j, j["s"], A, FINAL)), flush=True)
