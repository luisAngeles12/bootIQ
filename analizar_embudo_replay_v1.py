"""Embudo por etapas del replay operativo offline, sobre un mismo universo.

Etiqueta de cada candidata: cierre de la vela siguiente contra cierre de la vela
de senal (igual que backtest_bot_real.resultado_binario). Empate = no ganada, y
se cuenta aparte. No son liquidaciones del broker.

Uso: analizar_embudo_replay_v1.py VELAS.parquet CARPETA_REPLAY [PAYOUT]
"""
import collections
import glob
import math
import pickle
import sys


def wilson(w, n, z=1.96):
    if not n:
        return 0.0, 0.0
    p, d = w / n, 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return 100 * (c - m) / d, 100 * (c + m) / d


def linea(nombre, resultados, payout):
    w = sum(r > 0 for r in resultados)
    l = sum(r < 0 for r in resultados)
    n = w + l
    if not n:
        return f"{nombre:46s} n=0"
    lo, hi = wilson(w, n)
    ev = (w * payout - l) / (n + sum(r == 0 for r in resultados))
    return (f"{nombre:46s} n={n:6d} acierto={100 * w / n:5.2f}% "
            f"IC95=[{lo:5.2f},{hi:5.2f}] EV={ev:+.3f}")


def cargar(carpeta):
    registros, candidatas = [], []
    for ruta in sorted(glob.glob(carpeta + "/*.pkl")):
        with open(ruta, "rb") as archivo:
            x = pickle.load(archivo)
        registros += [r for r in x["registros"]
                      if x["desde"] <= float(r["fecha_senal"]) - 60 < x["hasta"]]
        candidatas += x["candidatas"]
    return registros, candidatas


def signo(texto):
    return {"WIN": 1, "LOSS": -1}.get(str(texto).upper(), 0)


def bloques(resultados, tam=20, meta=12):
    b = [sum(r > 0 for r in resultados[i:i + tam])
         for i in range(0, len(resultados) - tam + 1, tam)]
    racha = mejor = 0
    for x in b:
        racha = racha + 1 if x >= meta else 0
        mejor = max(mejor, racha)
    return len(b), sum(x >= meta for x in b), mejor


def main(ruta_velas, carpeta, payout=0.85):
    import pandas as pd

    registros, candidatas = cargar(carpeta)
    v = pd.read_parquet(ruta_velas, columns=["activo", "from", "close"])
    cierre = dict(zip(zip(v["activo"], v["from"]), v["close"]))

    def etiqueta(activo, ts, direccion):
        a, b = cierre.get((activo, ts)), cierre.get((activo, ts + 60))
        if a is None or b is None:
            return None
        s = (b > a) - (b < a)
        return s if direccion == "call" else -s

    cand = [(c, etiqueta(c[0], c[1], c[3])) for c in candidatas]
    cand = [(c, r) for c, r in cand if r is not None]
    P = lambda n, r: print(linea(n, r, payout))
    print("==", carpeta, "registros", len(registros), "candidatas", len(cand))
    P("1. candidatas brutas (todas)", [r for _, r in cand])
    por = collections.defaultdict(list)
    for c, r in cand:
        por[c[2]].append(r)
    for k in sorted(por, key=lambda k: -len(por[k])):
        P("   " + str(k), por[k])
    P("2. ganadora del ranking por activo", [signo(r["resultado_hipotetico"]) for r in registros])
    por = collections.defaultdict(list)
    for c, r in cand:
        por[c[5]].append(r)
    for k in por:
        P("3. Cerebro: " + str(k), por[k])
    print("4. calibracion probabilidad_v3 (muestra>=12)")
    por = collections.defaultdict(list)
    for c, r in cand:
        if c[6] and (c[7] or 0) >= 12:
            por[min(int(float(c[6]) // 2.5) * 2.5, 60)].append(r)
    for k in sorted(por):
        P(f"   estimada {k:.1f}-{k + 2.5:.1f}", por[k])
    estados = collections.defaultdict(list)
    for r in sorted(registros, key=lambda r: float(r["fecha"])):
        estados[r["estado_operacion"]].append(r)
    for k, rs in estados.items():
        P("5. " + k + " (entrada inmediata)", [signo(r["resultado_hipotetico"]) for r in rs])
        if k.startswith("OPERADA"):
            P("   " + k + " (entrada del protocolo)", [signo(r["resultado"]) for r in rs])
    oper = sorted((r for k, rs in estados.items() if k.startswith("OPERADA") for r in rs),
                  key=lambda r: float(r["fecha"]))
    res = [signo(r["resultado"]) for r in oper]
    P("6. TOTAL OPERADAS", res)
    print("   bloques de 20: total=%d con>=12: %d racha maxima=%d" % bloques(res))
    return registros, cand


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.85)
