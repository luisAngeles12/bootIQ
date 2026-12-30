"""PROTOCOLO_ESTRATEGIAS_REDES_20261230.md. Uso: redes.py GRUPO MINUTOS [--final A,B N]"""
import sys

import numpy as np
import pandas as pd

import binarias as bi
import minuto_binario as mb


def estrategias(v, minutos):
    a, c, o = v["activo"], v["close"], v["open"]
    g = lambda x: x.groupby(a)
    S = lambda x, k=1: g(x).shift(k)
    R = lambda x, n, f: getattr(x.groupby(a).rolling(n), f)().reset_index(level=0, drop=True).sort_index()
    ema = lambda n: g(c).transform(lambda x: x.ewm(span=n, adjust=False, min_periods=n).mean())
    dif = g(c).diff()

    def rsi(n):
        w = lambda x: g(x).transform(lambda y: y.ewm(alpha=1 / n, adjust=False, min_periods=n).mean())
        s = w(dif.clip(lower=0))
        return 100 * s / (s + w(-dif.clip(upper=0))).replace(0, np.nan)

    lado = lambda sube, baja: sube.fillna(False).astype(int) - baja.fillna(False).astype(int)
    col = np.sign(c - o)
    paso = 60 * minutos
    q = v["from"] // paso % 5  # posicion 0-4 de la vela recien cerrada
    seguido = lambda k: S(v["from"], k) == v["from"] - paso * k
    m3, m5 = R(col, 3, "sum"), R(col, 5, "sum")
    limpias = R((col != 0).astype(float), 3, "min") == 1
    limpias5 = R((col != 0).astype(float), 5, "min") == 1
    minoria = -np.sign(m3).where(limpias & seguido(2))
    e = {"mhi_1": minoria.where(q == 4), "mhi_2": S(minoria).where((q == 0) & seguido(3)), "mhi_3": S(minoria, 2).where((q == 1) & seguido(4)),
         "milhao": np.sign(m5).where((q == 4) & limpias5 & seguido(4)), "tres_vecinos": col.where(q == 2),
         "c3": S(col, 4).where((q == 4) & seguido(4)), "torres_gemelas": S(col, 3).where((q == 3) & seguido(3)), "padron_23": col.where(q == 0)}
    media, sd = R(c, 20, "mean"), R(c, 20, "std")
    alta, baja = media + 2 * sd, media - 2 * sd
    m14, s14 = R(c, 14, "mean"), R(c, 14, "std")
    a14, b14 = m14 + 2 * s14, m14 - 2 * s14
    r11, r7, r14 = rsi(11), rsi(7), rsi(14)
    e5, e9, e10, e21, e50, e200 = (ema(n) for n in (5, 9, 10, 21, 50, 200))
    dentro = r11.between(25, 75)
    e["bb14_rsi11"] = lado((S(c) < S(b14)) & (c > b14) & dentro & (e50 > e200) & (e200 > S(e200)),
                           (S(c) > S(a14)) & (c < a14) & dentro & (e50 < e200) & (e200 < S(e200)))
    e["rsi7_bb"] = lado((S(r7) < 20) & (np.minimum(v["min"], S(v["min"])) <= baja) & (col > 0) & (e5 > S(e5)),
                        (S(r7) > 80) & (np.maximum(v["max"], S(v["max"])) >= alta) & (col < 0) & (e5 < S(e5)))
    e["bollinger_iq"] = lado((S(c) < S(baja)) & (col > 0), (S(c) > S(alta)) & (col < 0))
    roc = 100 * (c / S(c, 5) - 1)
    maxi, mini = R(v["max"], 20, "max"), R(v["min"], 20, "min")
    sube = np.where(r14 < 22, 3, np.where(r14 < 30, 2, 0)) + 3 * (c <= baja) + 2 * (roc > .02) + 2 * ((col > 0) & (S(col) < 0)) + (v["min"] <= mini)
    cae = np.where(r14 > 78, 3, np.where(r14 > 70, 2, 0)) + 3 * (c >= alta) + 2 * (roc < -.02) + 2 * ((col < 0) & (S(col) > 0)) + (v["max"] >= maxi)
    e["puntaje_rsi_bb"] = lado((sube >= 6) & (sube > cae), (cae >= 6) & (cae > sube))
    k = 100 * R(((c - R(v["min"], 5, "min")) / (R(v["max"], 5, "max") - R(v["min"], 5, "min")).replace(0, np.nan)), 3, "mean")
    d = R(k, 3, "mean")
    e["ema5_10_rsi_est"] = lado((e5 > e10) & (S(e5) <= S(e10)) & (r14 > 50) & (k > d) & (k < 80),
                                (e5 < e10) & (S(e5) >= S(e10)) & (r14 < 50) & (k < d) & (k > 20))
    e["ema_9_21_retroceso"] = lado((e9 > e21) & (e21 > S(e21)) & (v["min"] <= e9) & (c > e9) & (col > 0),
                                   (e9 < e21) & (e21 < S(e21)) & (v["max"] >= e9) & (c < e9) & (col < 0))
    e["envolvente"] = lado((col > 0) & (S(col) < 0) & (c > S(o)) & (o <= S(c)), (col < 0) & (S(col) > 0) & (c < S(o)) & (o >= S(c)))
    cuerpo = (c - o).abs()
    abajo, arriba = np.minimum(c, o) - v["min"], v["max"] - np.maximum(c, o)
    e["rechazo_mecha"] = lado((cuerpo > 0) & (abajo >= 2 * cuerpo) & (abajo > arriba) & (v["min"] <= mini),
                              (cuerpo > 0) & (arriba >= 2 * cuerpo) & (arriba > abajo) & (v["max"] >= maxi))
    return e


def martingala(v, s, pago):
    """mhi_1 con dos martingalas que buscan recuperar lo perdido y ganar una unidad de pago."""
    y = [v["y"].groupby(v["activo"]).shift(-k) for k in range(3)]
    q = (s != 0) & s.notna() & y[0].notna() & y[1].notna() & y[2].notna()
    q &= (y[0] != 0) & (y[1] != 0) & (y[2] != 0)
    g = [(y[k][q] == s[q]).values for k in range(3)]
    ap = [1.0]
    for _ in range(2):
        ap.append((sum(ap) + pago) / pago)
    neto = np.select([g[0], g[1], g[2]], [pago, pago * ap[1] - ap[0], pago * ap[2] - ap[0] - ap[1]], -sum(ap))
    return f"n={q.sum()} acierto directo {100 * g[0].mean():.1f}% con 2 martingalas {100 * (g[0] | g[1] | g[2]).mean():.1f}% resultado por ciclo {neto.mean():+.3f} perdida cuando falla {-sum(ap):.1f}"


if __name__ == "__main__":
    grupo, minutos = sys.argv[1], int(sys.argv[2])
    _, mb.PAGO, (VALIDA, FINAL, FIN) = bi.GRUPO[grupo]
    eq = 100 / (1 + mb.PAGO)
    final = "--final" in sys.argv
    v = bi.cargar(grupo, minutos, FIN if final else FINAL)
    s = estrategias(v, minutos)
    s |= {k + "_contra": -x for k, x in list(s.items())}
    et = f"{grupo:8s} {minutos}m"
    if final:
        for k in sys.argv[4].split(","):
            m = mb.medir(v, s[k], FINAL, FIN, alfa=.05 / int(sys.argv[5]))
            print(et, k, "FINAL", mb.texto(m), "CONFIRMADA" if m["n"] >= mb.MINIMO and m["li"] > eq else "NO CONFIRMADA")
        sys.exit()
    for k, x in s.items():
        a, b, c = mb.medir(v, x, 0, VALIDA), mb.medir(v, x, VALIDA, FINAL), mb.medir(v, x, VALIDA, FINAL, "y2")
        print(et, f"{k:26s} TR {mb.texto(a)} | VA {mb.texto(b)} | tarde {c['wr']:5.2f}{' << AVANZA' if bi.avanza(a, b, c, eq, minutos) else ''}", flush=True)
    if minutos == 1:
        print(et, "MARTINGALA mhi_1", martingala(v, s["mhi_1"], mb.PAGO))
