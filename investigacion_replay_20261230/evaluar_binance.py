"""Retorno neto de las senales del bot en mercado real, segun PROTOCOLO_MERCADO_REAL.

Uso: evaluar_binance.py MINUTOS   (lee datos/replay/bin_<MINUTOS>m)
FINAL nunca se lee aqui: las senales y las salidas se cortan antes de septiembre.
"""
import collections
import os
import sys

import numpy as np
import pandas as pd

TRABAJO = os.environ["BOOTIQ_TRABAJO"]
sys.path.insert(0, TRABAJO + "/repo")
from analizar_embudo_replay_v1 import cargar

VALIDA = pd.Timestamp("2026-05-01").timestamp()
FINAL = pd.Timestamp("2026-09-01").timestamp()
SALIDAS = (1, 3, 12)


def resumen(bruto, dia, coste):
    """media neta (pb), t agrupado por dia, acierto neto."""
    neto = bruto - coste
    n = len(neto)
    if n < 2:
        return float("nan"), float("nan"), float("nan")
    media = neto.mean()
    grupos = pd.Series(neto - media).groupby(np.asarray(dia)).sum()
    g = len(grupos)
    ee = np.sqrt((grupos ** 2).sum() * g / max(g - 1, 1)) / n
    return media, media / ee if ee else float("nan"), 100 * (neto > 0).mean()


def salidas(barras, horizontes=SALIDAS):
    """Retorno bruto largo en pb: apertura siguiente -> apertura tras h barras contiguas."""
    b = barras.sort_values(["activo", "from"]).reset_index(drop=True)
    g = b.groupby("activo")
    entra = g["open"].shift(-1).where(g["from"].shift(-1) - b["from"] == 60)
    for h in horizontes:
        sale = g["open"].shift(-1 - h).where(g["from"].shift(-1 - h) - b["from"] == 60 * (h + 1))
        b[f"r{h}"] = 1e4 * (sale / entra - 1)
    return b


def fila(nombre, d, h):
    x = d[d[f"r{h}"].notna() & (d["real"] + 60 * MIN * (h + 1) < FINAL)]
    partes = []
    for et, q in (("TRAIN", x[x["real"] < VALIDA]), ("VALID", x[x["real"] >= VALIDA])):
        bruto = (q[f"r{h}"] * q["lado"]).values
        dia = (q["real"] // 86400).values
        m, t, w = resumen(bruto, dia, 10)
        partes.append((len(q), bruto.mean() if len(q) else float("nan"), m, t, w, resumen(bruto, dia, 4)[0]))
    a, v = partes
    pasa = a[2] > 0 and v[2] > 0 and v[3] >= 2 and v[0] >= 430
    print(f"{nombre:36s} h={h:2d} " + " | ".join(
        f"{e} n={p[0]:6d} bruto={p[1]:+6.2f} neto10={p[2]:+6.2f} t={p[3]:+5.1f} gana={p[4]:4.1f}% neto4={p[5]:+6.2f}"
        for e, p in (("TRAIN", a), ("VALID", v))) + ("  << PASA" if pasa else ""))
    return pasa


if __name__ == "__main__":
    MIN = int(sys.argv[1])
    barras = pd.read_parquet(f"{TRABAJO}/datos/binance_{MIN}m.parquet",
                             columns=["activo", "from", "real", "open"], filters=[("real", "<", int(FINAL))])
    b = salidas(barras)
    registros, cand = cargar(f"{TRABAJO}/datos/replay/bin_{MIN}m")
    c = pd.DataFrame([(x[0], x[1], x[2], x[3], x[5]) for x in cand],
                     columns=["activo", "from", "patron", "dir", "cerebro"])
    c["lado"] = np.where(c["dir"] == "call", 1, -1)
    c = c.merge(b, on=["activo", "from"])
    g = pd.DataFrame([(r["activo"], int(float(r["fecha_senal"])) - 60, r["direccion"], r["patron"],
                       str(r.get("accion_precio"))) for r in registros],
                     columns=["activo", "from", "dir", "patron", "zona"])
    g["lado"] = np.where(g["dir"] == "call", 1, -1)
    g = g.merge(b, on=["activo", "from"])
    print(f"=== marco {MIN} min | candidatas {len(c)} | ganadoras {len(g)} | Cerebro {dict(collections.Counter(c['cerebro']))}")
    pasan = 0
    for h in SALIDAS:
        pasan += fila("todas las candidatas", c, h)
        pasan += fila("ganadora del ranking", g, h)
        for p, q in c.groupby("patron"):
            pasan += fila("  " + p, q, h)
    print("configuraciones que pasan:", pasan, "de", 3 * (2 + c["patron"].nunique()))
