"""PROTOCOLO_1MIN_SESION20_20261230.md: expiracion de 1 minuto y sesiones de 20.

Uso: minuto_binario.py forex|cripto            TRAIN y VALIDACION
     minuto_binario.py forex|cripto --final A,B abre FINAL para esas estrategias
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier

D = os.environ.get("BOOTIQ_TRABAJO", "") + "/datos"
T = lambda s: int(pd.Timestamp(s).timestamp())
MERCADO = {
    "forex": (D + "/forex/m1.parquet", T("2026-01-01"), T("2026-07-01"), T("2026-12-01")),
    "cripto": (D + "/binance_1m.parquet", T("2026-05-01"), T("2026-09-01"), T("2026-12-01")),
}
PAGO, EQUILIBRIO, MINIMO, UMBRAL = 0.85, 100 / 1.85, 430, 0.56


def preparar(v):
    """Etiquetas: +1 sube, -1 baja, 0 empate, NaN sin vela contigua. y2 = entrar una vela despues."""
    v = v.sort_values(["activo", "from"], ignore_index=True)
    g = v.groupby("activo")
    s = np.sign(v["close"] - v["open"])
    for k, c in ((1, "y"), (2, "y2")):
        v[c] = s.groupby(v["activo"]).shift(-k).where(g["from"].shift(-k) == v["from"] + 60 * k)
    return v


def sin_cierre_ny(v):
    """Forex: el bid cae y rebota entre las 16 y 19 h de Nueva York porque se abre el spread; no es movimiento cobrable."""
    h = pd.to_datetime(v["from"], unit="s", utc=True).dt.tz_convert("America/New_York").dt.hour
    v.loc[h.between(16, 19), ["y", "y2"]] = np.nan
    return v


def reglas(v):
    """Direccion de seguimiento (+1/-1/0) con datos hasta el cierre de cada vela."""
    a = v["activo"]
    R = lambda x, n, f: getattr(x.groupby(a).rolling(n), f)().reset_index(level=0, drop=True).sort_index()
    c = v["close"]
    r = np.log(c / v["open"])
    col = np.sign(r)
    z = r / R(r.groupby(a).shift(1), 60, "std").replace(0, np.nan)
    dif = c.groupby(a).diff()
    sube = R(dif.clip(lower=0), 14, "mean")
    rsi = 100 * sube / (sube + R(-dif.clip(upper=0), 14, "mean")).replace(0, np.nan)
    m, d = R(c, 20, "mean"), R(c, 20, "std")
    alto, bajo = R(v["max"].groupby(a).shift(1), 60, "max"), R(v["min"].groupby(a).shift(1), 60, "min")
    lado = lambda arriba, abajo: arriba.astype(int) - abajo.astype(int)
    s = {"color": col}
    s |= {f"seguidas_{n}": R(col, n, "sum").pipe(lambda x: lado(x == n, x == -n)) for n in (3, 5)}
    s |= {f"vela_{n}sd": lado(z > n, z < -n) for n in (2, 3)}
    s["bollinger"] = lado(c > m + 2 * d, c < m - 2 * d)
    s["rsi_80_20"] = lado(rsi > 80, rsi < 20)
    s["ruptura_60"] = lado(c > alto, c < bajo)
    return s | {k + "_contra": -x for k, x in list(s.items())}


def variables(v):
    a = v["activo"]
    c = np.log(v["close"])
    r = c.groupby(a).diff()
    M = lambda x, n: x.groupby(a).rolling(n).mean().reset_index(level=0, drop=True).sort_index()
    sd = np.sqrt(M(r ** 2, 60)).replace(0, np.nan)
    X = {"sd": sd, "sd_rel": np.sqrt(M(r ** 2, 5)) / sd, "hora": v["from"] // 3600 % 24, "minuto": v["from"] // 60 % 60}
    for k in (1, 2, 3, 5, 10, 20, 60):
        X[f"mv{k}"] = c.groupby(a).diff(k) / sd / np.sqrt(k)
        if k <= 5:
            X[f"mkt{k}"] = X[f"mv{k}"].groupby(v["from"]).transform("mean")
    rango = (v["max"] - v["min"]).replace(0, np.nan)
    X["pos"], X["cuerpo"] = (v["close"] - v["min"]) / rango, (v["close"] - v["open"]) / rango
    for k in (1, 5):
        X[f"vol{k}"] = np.log((M(v["volume"], k) / M(v["volume"], 60)).replace(0, np.nan))
    if "taker" in v:
        f = 2 * v["taker"] / v["volume"].replace(0, np.nan) - 1
        X |= {"flujo1": f, "flujo5": M(f, 5)}
    return pd.DataFrame(X).astype("float32")


def modelo(X, y, max_filas=1_500_000):
    i = np.flatnonzero((y != 0) & y.notna())
    if len(i) > max_filas:
        i = np.random.default_rng(0).choice(i, max_filas, replace=False)
    return HistGradientBoostingClassifier(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=1000,
                                          l2_regularization=10, random_state=0, early_stopping=False).fit(X.iloc[i], y.iloc[i] > 0)


def senal_modelo(v, X, valida, por_dias=False):
    """TRAIN: prediccion cruzada por meses (o por dias) en tres bloques seguidos, con un dia de margen. Despues: ajuste en TRAIN."""
    p = pd.Series(np.nan, index=v.index)
    tr = v["from"] < valida - 180
    mes = pd.to_datetime(v["from"], unit="s").dt.month.where(tr) if not por_dias else (v["from"] // 86400).where(tr)
    orden = v.loc[tr].groupby(mes[tr])["from"].min().sort_values().index
    bloques = np.array_split(orden, 3)
    for b in bloques:
        q = mes.isin(b)
        a, z = v.loc[q, "from"].min() - 86400, v.loc[q, "from"].max() + 86400
        d = tr & ~v["from"].between(a, z)
        p[q] = modelo(X[d], v.loc[d, "y"]).predict_proba(X[q])[:, 1]
    r = v["from"] >= valida
    p[r] = modelo(X[tr], v.loc[tr, "y"]).predict_proba(X[r])[:, 1]
    return p


def medir(v, s, a, b, col="y", alfa=.05):
    q = (v["from"] >= a) & (v["from"] < b - 180) & (s != 0) & s.notna() & v[col].notna()
    gana = (s[q] * v.loc[q, col]).values
    t = v.loc[q, "from"].values
    x = pd.DataFrame({"g": gana > 0, "n": gana != 0, "dia": t // 86400}).groupby("dia").sum()
    n = x["n"].sum()
    if not n:
        return dict(n=0, wr=np.nan, li=np.nan, sesiones=0, positivas=np.nan, media=np.nan)
    wr = x["g"].sum() / n
    ee = np.sqrt(((x["g"] - wr * x["n"]) ** 2).sum() * len(x) / max(len(x) - 1, 1)) / n
    pago = np.where(gana > 0, PAGO, np.where(gana < 0, -1.0, 0.0))[np.argsort(t, kind="stable")]
    k = len(pago) // 20
    ses = pago[:20 * k].reshape(k, 20).sum(axis=1)
    return dict(n=int(n), wr=100 * wr, li=100 * (wr - norm.ppf(1 - alfa) * ee), sesiones=k,
                positivas=100 * (ses > 0).mean() if k else np.nan, media=ses.mean() if k else np.nan)


def pasa(tr, va):
    return min(tr["n"], va["n"]) >= MINIMO and tr["wr"] > EQUILIBRIO and va["li"] > EQUILIBRIO


def texto(m):
    return f"n={m['n']:7d} wr={m['wr']:5.2f} li={m['li']:5.2f} ses+={m['positivas']:4.1f}% media={m['media']:+5.2f}"


if __name__ == "__main__":
    ruta, VALIDA, FINAL, FIN = MERCADO[sys.argv[1]]
    solo = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[2] == "--final" else None
    v = preparar(pd.read_parquet(ruta, filters=[("from", "<", FIN if solo else FINAL)]))
    if sys.argv[1] == "forex":
        v = sin_cierre_ny(v)
    s = reglas(v)
    if solo is None or "modelo" in solo:
        p = senal_modelo(v, variables(v), VALIDA)
        s["modelo"] = (p >= UMBRAL).astype(int) - (p <= 1 - UMBRAL).astype(int)
    if solo:
        for k in solo:
            m = medir(v, s[k], FINAL, FIN, alfa=.05 / len(solo))
            print(k, "FINAL", texto(m), "CONFIRMADA" if m["n"] >= MINIMO and m["li"] > EQUILIBRIO else "NO CONFIRMADA",
                  "| una vela tarde", texto(medir(v, s[k], FINAL, FIN, "y2")))
        sys.exit()
    print(sys.argv[1], len(v), "velas; empates %.1f%%" % (100 * (v["y"] == 0).sum() / v["y"].notna().sum()))
    for k, x in s.items():
        a, b = medir(v, x, 0, VALIDA), medir(v, x, VALIDA, FINAL)
        print(f"{k:19s} TR {texto(a)} | VA {texto(b)} | tarde {medir(v, x, VALIDA, FINAL, 'y2')['wr']:5.2f}{' << PASA' if pasa(a, b) else ''}")
    for u in (.51, .52, .53, .54, .55, .56, .57, .58, .60):
        x = (p >= u).astype(int) - (p <= 1 - u).astype(int)
        print(f"  descriptivo modelo p>={u:.2f} TR {texto(medir(v, x, 0, VALIDA))} | VA {texto(medir(v, x, VALIDA, FINAL))}")
