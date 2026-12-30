"""Contrasta las 25 estrategias de PROTOCOLO_DIARIO_20261230.md.

Uso: estrategias_diarias.py            TRAIN y VALIDACION (los datos se cortan en 2025)
     estrategias_diarias.py --final A,B  abre FINAL solo para las estrategias indicadas
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

D = os.environ.get("BOOTIQ_TRABAJO", "") + "/datos/diario"
DIA = 86400
T = lambda s: int(pd.Timestamp(s).timestamp())
TRAIN, VALIDA, FINAL, FIN = T("2020-07-01"), T("2023-01-01"), T("2025-01-01"), T("2026-12-01")
ESTABLES = {"USDCUSDT", "BUSDUSDT", "TUSDUSDT", "FDUSDUSDT", "USDPUSDT", "DAIUSDT", "USTUSDT",
            "USTCUSDT", "USDEUSDT", "USD1USDT", "EURUSDT", "PAXUSDT"}
N, HISTORIA, COSTE = 30, 120, 0.0010


def cargar(limite):
    v = pd.concat([pd.read_parquet(f) for f in glob.glob(D + "/velas/*.parquet")])
    v = v[(v["t"] < limite) & ~v["activo"].isin(ESTABLES) & (v["close"] > 0)]
    f = pd.concat([pd.read_parquet(x) for x in glob.glob(D + "/financiacion/*.parquet")])
    f = f[(f["t"] < limite) & f["activo"].isin(v["activo"].unique())]
    return v, f


def matrices(v, f, paso):
    """Indice = hora de CIERRE de la barra. fin[i] = financiacion cobrada en (i-1, i]."""
    v = v.assign(b=(v["t"] // paso + 1) * paso)
    g = v.sort_values("t").groupby(["b", "activo"])
    m = {c: getattr(g[c], fn)().unstack() for c, fn in
         (("close", "last"), ("max", "max"), ("min", "min"), ("quote", "sum"))}
    idx = np.arange(m["close"].index.min(), m["close"].index.max() + 1, paso)
    m = {k: x.reindex(idx) for k, x in m.items()}
    ultimo = m["close"].apply(pd.Series.last_valid_index)
    vivo = pd.DataFrame({a: idx <= ultimo[a] for a in m["close"]}, index=idx)
    m["close"] = m["close"].ffill().where(vivo)
    fi = f.assign(b=-(-f["t"] // paso) * paso).groupby(["b", "activo"])["tasa"].sum().unstack()
    m["fin"] = fi.reindex(index=idx, columns=m["close"].columns).fillna(0.0)
    return m


def base(m, barras_dia):
    """Universo y peso por volatilidad, con datos hasta el cierre de cada barra."""
    c, d = m["close"], barras_dia
    vol30 = m["quote"].fillna(0).rolling(30 * d).median().where(c.notna())
    apto = vol30.where((c.notna().cumsum() >= HISTORIA * d) & (vol30 > 0))
    dentro = apto.rank(axis=1, ascending=False, method="first") <= N
    r = c.pct_change(fill_method=None)
    va = r.rolling(30 * d).std() * np.sqrt(365 * d)
    peso = (0.20 / va.clip(lower=0.05) / N).clip(upper=0.10).where(dentro)
    return dentro, peso


def donchian(m, entra, sale):
    c = m["close"]
    a, b = m["max"].rolling(entra).max().shift(1), m["min"].rolling(entra).min().shift(1)
    x, y = m["min"].rolling(sale).min().shift(1), m["max"].rolling(sale).max().shift(1)
    C, A, B, X, Y = (z.values for z in (c, a, b, x, y))
    s, out = np.zeros(C.shape[1]), np.zeros(C.shape)
    for i in range(len(C)):
        s = np.where((s > 0) & (C[i] < X[i]), 0, s)
        s = np.where((s < 0) & (C[i] > Y[i]), 0, s)
        s = np.where(C[i] > A[i], 1, np.where(C[i] < B[i], -1, s))
        s = np.where(np.isnan(C[i]), 0, s)
        out[i] = s
    return pd.DataFrame(out, c.index, c.columns)


def senales_diarias(m, dentro):
    c = m["close"]
    s = {f"tendencia_{k}d": np.sign(c / c.shift(k) - 1) for k in (7, 30, 90)}
    s |= {"donchian_20_10": donchian(m, 20, 10), "donchian_55_20": donchian(m, 55, 20)}
    s |= {f"medias_{a}_{b}": np.sign(c.rolling(a).mean() - c.rolling(b).mean()) for a, b in ((10, 50), (20, 100))}
    s |= {k + "_larga": x.clip(lower=0) for k, x in list(s.items())}

    def quintos(x):
        p = x.where(dentro).rank(axis=1, pct=True)
        return (p > .8).astype(float) - (p <= .2).astype(float)

    s |= {f"momento_rel_{k}d": quintos(c / c.shift(k) - 1) for k in (7, 30)}
    s |= {f"reversion_rel_{k}d": -quintos(c / c.shift(k) - 1) for k in (1, 3)}
    s["financiacion_7d"] = -quintos(m["fin"].rolling(7).sum())
    return s


def senales_4h(m):
    c = m["close"]
    s = {f"4h_tendencia_{k}": np.sign(c / c.shift(k) - 1) for k in (42, 180)}
    s["4h_donchian_120_60"] = donchian(m, 120, 60)
    return s | {k + "_larga": x.clip(lower=0) for k, x in list(s.items())}


def cartera(senal, peso, m, retraso=0):
    """Retorno neto por barra y resultado de cada operacion (tramo con el mismo signo)."""
    w = (senal * peso).fillna(0.0)
    w = w.div(w.abs().sum(axis=1).clip(lower=1.0), axis=0).shift(retraso).fillna(0.0)
    r = m["close"].pct_change(fill_method=None).fillna(0.0).values
    vivo, W, F = m["close"].notna().values, w.values, m["fin"].values
    neto, act = np.zeros(len(W)), np.zeros(W.shape[1])
    bruto_total = giro_total = 0.0
    contrib = np.zeros(W.shape)
    for i in range(len(W)):
        g = act * r[i] - act * F[i]            # lo que tenia desde el cierre anterior
        neto[i] = g.sum()
        deriva = act * (1 + r[i]) / (1 + neto[i])
        nuevo = np.where(vivo[i], W[i], 0.0)
        giro = np.abs(nuevo - deriva)
        neto[i] -= COSTE * giro.sum()
        contrib[i] = g - COSTE * giro
        bruto_total += g.sum()
        giro_total += giro.sum()
        act = nuevo
    signo = np.sign(np.vstack([np.zeros(W.shape[1]), np.where(vivo, W, 0)[:-1]]))
    ops = []
    for j in np.flatnonzero((signo != 0).any(axis=0)):
        s = signo[:, j]
        corte = np.flatnonzero(np.diff(s) != 0) + 1
        for a, b in zip(np.r_[0, corte], np.r_[corte, len(s)]):
            if s[a] != 0:
                ops.append((w.index[a], contrib[a:b, j].sum()))
    return pd.Series(neto, w.index), ops, giro_total


def diario(x):
    return x.groupby((x.index - 1) // DIA * DIA).sum()


def medir(x, a, b):
    """Sharpe anual, t (Newey-West, 10 dias), retorno anual y peor caida, sobre dias en [a, b)."""
    x = x[(x.index >= a) & (x.index < b)]
    e = x - x.mean()
    var = (e ** 2).sum() + 2 * sum((1 - k / 11) * (e.values[k:] * e.values[:-k]).sum() for k in range(1, 11))
    cap = (1 + x).cumprod()
    caida = (cap / cap.cummax().clip(lower=1) - 1).min()
    return dict(sharpe=x.mean() / x.std() * np.sqrt(365) if x.std() else 0.0,
                t=x.sum() / np.sqrt(var) if var > 0 else 0.0,
                anual=100 * x.mean() * 365, caida=100 * caida, dias=100 * (x > 0).mean())


def pasa(tr, va, j):
    return tr["sharpe"] >= .5 and va["sharpe"] >= .5 and j["t"] >= 2


def preparar(limite):
    v, f = cargar(limite)
    d, h = matrices(v, f, DIA), matrices(v, f, DIA // 6)
    dd, pd_ = base(d, 1)
    _, ph = base(h, 6)
    return (d, dd, pd_, senales_diarias(d, dd)), (h, ph, senales_4h(h))


def correr(limite, retraso=0, solo=None):
    (d, dd, pdia, sd), (h, ph, sh) = preparar(limite)
    res = {}
    for k, (s, p, m) in ({k: (s, pdia, d) for k, s in sd.items()} | {k: (s, ph, h) for k, s in sh.items()}).items():
        if solo is None or k in solo:
            x, ops, giro = cartera(s, p, m, retraso)
            res[k] = (diario(x), ops, giro)
    uno = pd.DataFrame(1.0, d["close"].index, d["close"].columns)
    btc = uno * (uno.columns == "BTCUSDT")
    ref = {"mantener BTC": diario(cartera(btc, uno, d)[0]),
           "universo a partes iguales": diario(cartera(dd.astype(float), uno / N, d)[0])}
    return res, ref, d, dd


def texto(q):
    return f"Sh={q['sharpe']:+5.2f} t={q['t']:+5.1f} anual={q['anual']:+6.1f}% caida={q['caida']:6.1f}% dias+={q['dias']:4.1f}%"


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--final":
        solo = sys.argv[2].split(",")
        res, ref, *_ = correr(FIN, solo=solo)
        media = sum(res[k][0] for k in solo) / len(solo)
        for k, x in {**{k: res[k][0] for k in solo}, "PROMEDIO (juzgado)": media, **ref}.items():
            print(f"{k:28s} FINAL {texto(medir(x, FINAL, FIN))}")
        ops = [o for k in solo for t, o in res[k][1] if t >= FINAL]
        print(f"operaciones FINAL {len(ops)} ganadoras {100 * np.mean(np.array(ops) > 0):.1f}%")
        sys.exit()
    res, ref, d, dentro = correr(FINAL)
    r = d["close"].pct_change(fill_method=None).where(dentro.shift(1, fill_value=False))
    print("pares con datos", d["close"].shape[1], "| usados en el universo", int(dentro.any().sum()),
          "| retirados antes de 2025 entre los usados", int((dentro.any() & d["close"].iloc[-2].isna()).sum()))
    print("retornos diarios extremos en universo:", r.stack().nlargest(3).round(2).to_dict())
    print("estrategias", len(res))
    si = []
    for k, (x, ops, giro) in res.items():
        a, b, j = medir(x, TRAIN, VALIDA), medir(x, VALIDA, FINAL), medir(x, TRAIN, FINAL)
        o = np.array([v for t, v in ops if t >= TRAIN])
        ok = pasa(a, b, j)
        si += [k] if ok else []
        print(f"{k:28s} TRAIN {texto(a)} | VALID {texto(b)} | t junta={j['t']:+4.1f} ops={len(o)} ganan={100 * (o > 0).mean():4.1f}%{'  << PASA' if ok else ''}")
    for k, x in ref.items():
        print(f"{k:28s} TRAIN {texto(medir(x, TRAIN, VALIDA))} | VALID {texto(medir(x, VALIDA, FINAL))}")
    print("PASAN:", ",".join(si) or "ninguna")
