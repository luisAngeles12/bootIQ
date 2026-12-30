"""Busca contextos ganadores en TRAIN y los contrasta una sola vez en TEST.

Regla fijada antes de mirar TEST: combinaciones de 1 a 3 campos del registro
original, soporte TRAIN >= MIN_N y acierto TRAIN >= 56%. En TEST se informa el
acierto conjunto de todas las elegidas y cuales superan 54.05% (equilibrio con
pago 85%) tras corregir por comparaciones multiples (Holm, unilateral).

Control: el mismo proceso con etiquetas TRAIN permutadas indica cuantas
combinaciones "buenas" aparecen solo por azar.

Uso: buscar_subgrupos_replay_v1.py REPLAY_TRAIN REPLAY_TEST [MIN_N]
"""
import itertools
import sys

import numpy as np
import pandas as pd
from scipy.stats import binom

from analizar_embudo_replay_v1 import cargar, signo, wilson

CAMPOS = ["patron", "direccion", "tipo_mercado", "calidad_mercado",
          "estado_tendencia", "accion_precio", "pa_tipo", "pa_direccion",
          "tipo_ruptura", "nivel_consenso", "calidad", "base_estrategia",
          "subtipo_setup", "estado_setup", "tipo_setup", "activo",
          "rsi_banda", "hora_bloque"]
EQUILIBRIO = 1 / 1.85
META_TRAIN = 0.56


def tabla(carpeta):
    registros, _ = cargar(carpeta)
    d = pd.DataFrame([{c: str(r.get(c, "")) for c in CAMPOS} |
                      {"y": signo(r["resultado_hipotetico"]), "rsi": r.get("rsi"),
                       "ts": float(r["fecha_senal"])} for r in registros])
    rsi = pd.to_numeric(d["rsi"], errors="coerce")
    d["rsi_banda"] = pd.cut(rsi, [0, 30, 40, 50, 60, 70, 100]).astype(str)
    d["hora_bloque"] = (d["ts"] // 14400 % 6).astype(int).astype(str)
    d[CAMPOS] = d[CAMPOS].fillna("nan").astype(object)
    return d


def agregados(d, combo, y):
    clave = d[combo[0]]
    for campo in combo[1:]:
        clave = clave + "|" + d[campo]
    return pd.Series(y).groupby(clave.values).agg(["sum", "size"])


def main(train, test, min_n=150):
    a, b = tabla(train), tabla(test)
    campos = [c for c in CAMPOS if a[c].nunique() > 1]
    combos = [c for k in (1, 2, 3) for c in itertools.combinations(campos, k)]
    ya, yb = (a["y"] > 0).astype(int).values, (b["y"] > 0).astype(int).values
    perm = np.random.default_rng(20261230).permutation(ya)
    print(f"TRAIN {len(a)} acierto {100 * ya.mean():.2f}% | TEST {len(b)} acierto {100 * yb.mean():.2f}% | combinaciones de campos {len(combos)}")
    elegidas, azar, probadas = [], 0, 0
    for combo in combos:
        g = agregados(a, combo, ya)
        g = g[g["size"] >= min_n]
        probadas += len(g)
        p = agregados(a, combo, perm)
        p = p[p["size"] >= min_n]
        azar += int((p["sum"] / p["size"] >= META_TRAIN).sum())
        buenas = g[g["sum"] / g["size"] >= META_TRAIN]
        if len(buenas):
            t = agregados(b, combo, yb).reindex(buenas.index).fillna(0)
            for k in buenas.index:
                elegidas.append((combo, k, int(buenas.at[k, "sum"]), int(buenas.at[k, "size"]),
                                 int(t.at[k, "sum"]), int(t.at[k, "size"])))
    print(f"subgrupos probados {probadas} | elegidos en TRAIN {len(elegidas)} | elegidos con etiquetas permutadas (azar) {azar}")
    if not elegidas:
        return
    wtr, ntr, wte, nte = (sum(e[i] for e in elegidas) for i in (2, 3, 4, 5))
    print(f"elegidos en conjunto (se solapan): TRAIN {100 * wtr / ntr:.2f}% -> TEST {100 * wte / max(nte, 1):.2f}%")
    filas = [(binom.sf(w - 1, n, EQUILIBRIO), c, k, x, m, w, n) for c, k, x, m, w, n in elegidas if n >= 50]
    filas.sort(key=lambda f: f[0])
    vivos = 0
    for i, f in enumerate(filas):
        if f[0] > 0.05 / (len(filas) - i):
            break
        vivos += 1
    print(f"con TEST n>=50: {len(filas)} | acierto TEST >=60%: {sum(f[5] / f[6] >= .6 for f in filas)} | superan equilibrio tras Holm: {vivos}")
    for p, c, k, x, m, w, n in filas[:8]:
        lo, hi = wilson(w, n)
        print(f"  p={p:.3f} TRAIN {100 * x / m:.1f}% ({m}) TEST {100 * w / n:.1f}% ({n}) IC95=[{lo:.1f},{hi:.1f}] {'+'.join(c)} = {k}"[:230])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 150)
