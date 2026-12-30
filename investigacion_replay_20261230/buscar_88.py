"""PROTOCOLO_BINARIAS_88_20261230.md. Uso: buscar_88.py ACTIVO [--azar | --final CLAVE,CLAVE N]"""
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier

import binarias as bi

INICIO = bi.T("2025-01-01")
VALIDA, FINAL, FIN = bi.REAL
GRUPOS = {"materias": ["XAUUSD", "XAGUSD", "BCOUSD"], "indices": ["SPXUSD", "NSXUSD", "GRXEUR", "FRXEUR", "HKXHKD", "JPXJPY"]}
ACTIVOS = {  # pago, referencias {nombre: [(serie, signo)]}
    "EURGBP": (.89, {"cruce": [("EURUSD", 1), ("GBPUSD", -1)]}),
    "GBPJPY": (.88, {"cruce": [("GBPUSD", 1), ("USDJPY", 1)], "eurjpy": [("EURJPY", 1)]}),
    "XAGUSD": (.89, {"oro": [("XAUUSD", 1)], "eurusd": [("EURUSD", 1)]}),
    "BCOUSD": (.88, {"usdcad": [("USDCAD", 1)], "spx": [("SPXUSD", 1)]}),
    "FRXEUR": (.89, {"dax": [("GRXEUR", 1)], "spx": [("SPXUSD", 1)]}),
    "GRXEUR": (.89, {"cac": [("FRXEUR", 1)], "nasdaq": [("NSXUSD", 1)], "spx": [("SPXUSD", 1)]}),
    "HKXHKD": (.88, {"nikkei": [("JPXJPY", 1)], "nasdaq": [("NSXUSD", 1)]}),
}
VENCE, UMBRALES, P_MODELO, MINIMO = (1, 5), (1.5, 2, 2.5, 3, 4), (.54, .56, .58, .60), 430


def cargar(activo, limite, inicio=INICIO):
    """Matrices de minutos seguidos: cierre de cada serie, y apertura del activo."""
    series = {activo} | {s for r in ACTIVOS[activo][1].values() for s, _ in r}
    partes = []
    for g in ("forex", "materias", "indices"):
        quiero = [s for s in series if s in GRUPOS.get(g, []) or (g == "forex" and not any(s in x for x in GRUPOS.values()))]
        if quiero:
            partes.append(pd.read_parquet(bi.GRUPO[g][0], columns=["activo", "from", "open", "close"],
                                          filters=[("activo", "in", quiero), ("from", ">=", inicio), ("from", "<", limite)]))
    v = pd.concat(partes)
    if set(v["activo"]) != series:
        raise SystemExit(f"faltan series: {series - set(v['activo'])}")
    t = np.arange(inicio, limite, 60)
    c = v.pivot(index="from", columns="activo", values="close").reindex(t)
    return t, np.log(c), np.log(v[v["activo"] == activo].set_index("from")["open"].reindex(t))


def resultados(t, c, o, vence, tarde=0):
    """Signo del movimiento desde la apertura siguiente hasta el vencimiento; NaN si falta una vela."""
    y = np.sign(c.shift(-vence - tarde) - o.shift(-1 - tarde)).round(0)
    h = [pd.to_datetime(t + 60 * k, unit="s", utc=True).tz_convert("America/New_York").hour for k in (0, 1, vence + tarde)]
    return y.mask(np.any([(x >= 16) & (x <= 19) for x in h], axis=0)).values


def movimientos(c, activo):
    """Todo se conoce al cierre de la vela t."""
    def z(x, k):
        sd = x.diff().rolling(60, min_periods=40).std().shift(1).replace(0, np.nan)
        return x.diff(k) / sd / np.sqrt(k)
    m = {f"propio{k}": z(c[activo], k) for k in (1, 2, 3, 5, 10, 20, 60)}
    for nombre, partes in ACTIVOS[activo][1].items():
        ref = sum(s * c[x] for x, s in partes)
        for k in (1, 2, 5):
            m[f"{nombre}{k}"] = z(ref, k) - m[f"propio{k}"]
    return m


def filtros(t, c):
    hora = t // 3600 % 24
    sd = c.diff().rolling(60, min_periods=40).std()
    base = sd.rolling(1440, min_periods=300).median()
    f = {"siempre": np.ones(len(t), bool), "vol_alta": (sd > 1.25 * base).values, "vol_baja": (sd < .8 * base).values}
    return f | {f"{h:02d}-{h + 4:02d}h": (hora >= h) & (hora < h + 4) for h in range(0, 24, 4)}


def variables(t, m, c):
    X = pd.DataFrame(m)
    X["hora"], X["minuto"] = t // 3600 % 24, t // 60 % 60
    sd = c.diff().rolling(60, min_periods=40).std()
    X["sd"] = sd / sd.rolling(1440, min_periods=300).median()
    return X.values.astype("float32")


def ajustar(X, y, q):
    q = q & np.isfinite(y) & (y != 0) & np.isfinite(X[:, 0])
    return HistGradientBoostingClassifier(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=1000, l2_regularization=10,
                                          random_state=0, early_stopping=False).fit(X[q], y[q] > 0)


def en_entrenamiento(t):
    return (t >= INICIO) & (t < VALIDA - 900)


def prob_modelo(t, m, c, y):
    X, tr, p = variables(t, m, c), en_entrenamiento(t), np.full(len(t), np.nan)
    cortes = np.linspace(INICIO, VALIDA, 4)
    for a, b in zip(cortes, cortes[1:]):
        q = (t >= a) & (t < b)
        p[q] = ajustar(X, y, tr & ((t < a - 86400) | (t >= b + 86400))).predict_proba(X[q])[:, 1]
    fuera = (t < INICIO) | (t >= VALIDA)
    p[fuera] = ajustar(X, y, tr).predict_proba(X[fuera])[:, 1]
    p[~np.isfinite(X[:, 0])] = np.nan
    return p


def senales(t, m, c, y):
    """Genera (clave, indices, direccion). La version contra se obtiene al medir."""
    f = filtros(t, c)
    for nombre, z in m.items():
        z = z.values
        for u in UMBRALES:
            i = np.flatnonzero(np.abs(z) > u)
            for k, q in f.items():
                j = i[q[i]]
                yield f"{nombre}>{u}|{k}", j, np.sign(z[j])
    p = prob_modelo(t, m, c, y)
    for u in P_MODELO:
        i = np.flatnonzero((p >= u) | (p <= 1 - u))
        yield f"modelo>{u}|siempre", i, np.sign(p[i] - .5)


def medir(t, y, i, s, a, b, alfa=.05):
    """(n, acierto, limite inferior) sin empates, agrupado por dias; el fin deja sitio al vencimiento."""
    i, s = (x[(t[i] >= a) & (t[i] < b - 900)] for x in (i, s))
    g = s * y[i]
    q = np.isfinite(g) & (g != 0)
    n = q.sum()
    if n < 2:
        return int(n), np.nan, np.nan
    dia = t[i][q] // 86400
    dia -= dia.min()
    N = np.bincount(dia)
    G = np.bincount(dia, g[q] > 0)[N > 0]
    N = N[N > 0]
    wr, k = G.sum() / n, len(N)
    ee = np.sqrt(((G - wr * N) ** 2).sum() * k / max(k - 1, 1)) / n
    return int(n), 100 * wr, 100 * (wr - norm.ppf(1 - alfa) * ee)


if __name__ == "__main__":
    activo = sys.argv[1]
    pago = ACTIVOS[activo][0]
    eq = 100 / (1 + pago)
    final = "--final" in sys.argv
    t, c, o = cargar(activo, FIN if final else FINAL)
    m = movimientos(c, activo)
    pruebas, avanzan, mejores = 0, [], []
    for vence in VENCE:
        y, y2 = resultados(t, c[activo], o, vence), resultados(t, c[activo], o, vence, 1)
        if "--azar" in sys.argv:
            y = np.where(np.isfinite(y), np.random.default_rng(vence).choice([-1., 1.], len(y)), np.nan)
        for k, i, s in senales(t, m, c[activo], y):
            for lado, d in (("favor", 1), ("contra", -1)):
                clave = f"{activo}:{vence}m:{k}:{lado}"
                if final:
                    if clave in sys.argv[3].split(","):
                        r = medir(t, y, i, d * s, FINAL, FIN, .05 / int(sys.argv[4]))
                        tarde = medir(t, y2, i, d * s, FINAL, FIN)
                        print(clave, "FINAL n=%d wr=%.2f li=%.2f" % r, "tarde %.2f" % tarde[1], "eq %.2f" % eq,
                              "CONFIRMADA" if r[0] >= MINIMO and r[2] > eq else "NO CONFIRMADA", flush=True)
                    continue
                pruebas += 1
                a, b = medir(t, y, i, d * s, 0, VALIDA), medir(t, y, i, d * s, VALIDA, FINAL)
                if min(a[0], b[0]) < MINIMO:
                    continue
                fila = (b[2], f"{clave:44s} TR n={a[0]} {a[1]:.2f} li={a[2]:.2f} | VA n={b[0]} {b[1]:.2f} li={b[2]:.2f}"
                              f" | tarde {medir(t, y2, i, d * s, VALIDA, FINAL)[1]:.2f} | eq {eq:.2f}")
                (avanzan if a[2] > eq and b[2] > eq else mejores).append((min(a[1], b[1]),) + fila)
    if not final:
        print(f"{activo} pruebas {pruebas} avanzan {len(avanzan)}")
        for x in sorted(avanzan, key=lambda x: -x[1]):
            print("  AVANZA", x[2])
        for x in sorted(mejores, key=lambda x: -x[0])[:3]:
            print("  mejor no", x[2])
