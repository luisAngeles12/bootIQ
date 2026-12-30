"""Mide las dos estrategias EURGBP de 5 minutos con los precios de IQ Option. PROTOCOLO_EURGBP_IQ_20261230.md

Solo lectura en PRACTICE: descarga velas de 1 minuto y no envia ordenes. Tarda entre 5 y 15 minutos.
Uso: python probar_eurgbp_iq_practice.py
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent
SERIES = ("EURGBP-op", "EURUSD-op", "GBPUSD-op")
T = lambda s: int(pd.Timestamp(s).timestamp())
DESDE, NUEVO, PAGO = T("2026-07-01"), T("2026-11-14"), .89


def movimientos(c):
    """Igual que buscar_88.movimientos para EURGBP; c: logaritmo de los cierres, un minuto por fila."""
    def z(x, k):
        sd = x.diff().rolling(60, min_periods=40).std().shift(1).replace(0, np.nan)
        return x.diff(k) / sd / np.sqrt(k)
    eg, ref = c.iloc[:, 0], c.iloc[:, 1] - c.iloc[:, 2]
    m = {f"propio{k}": z(eg, k) for k in (1, 2, 3, 5, 10, 20, 60)}
    for k in (1, 2, 5):
        m[f"cruce{k}"] = z(ref, k) - m[f"propio{k}"]
    return m


def variables(t, m, c):
    X = pd.DataFrame(m)
    X["hora"], X["minuto"] = t // 3600 % 24, t // 60 % 60
    sd = c.iloc[:, 0].diff().rolling(60, min_periods=40).std()
    X["sd"] = sd / sd.rolling(1440, min_periods=300).median()
    return X.values.astype("float32")


def probabilidad(modelo, X):
    total = np.full(len(X), modelo["base"])
    filas = np.arange(len(X))
    for a in modelo["arboles"]:
        a = {k: np.asarray(v) for k, v in a.items()}
        n = np.zeros(len(X), int)
        while not a["hoja"][n].all():
            x = X[filas, a["variable"][n]]
            izq = np.where(np.isnan(x), a["falta_izq"][n] == 1, x <= a["corte"][n])
            n = np.where(a["hoja"][n] == 1, n, np.where(izq, a["izq"][n], a["der"][n]))
        total += a["valor"][n]
    p = 1 / (1 + np.exp(-total))
    return np.where(np.isfinite(X[:, 0]), p, np.nan)


def resultado(t, c, o, tarde=0):
    """+1/-1/0 de la opcion de 5 minutos abierta en la vela siguiente; sin velas o de 16 a 19 h de Nueva York, NaN."""
    y = np.sign((c.shift(-5 - tarde) - o.shift(-1 - tarde)).round(9))
    h = [pd.to_datetime(t + 60 * k, unit="s", utc=True).tz_convert("America/New_York").hour for k in (0, 1, 5 + tarde)]
    return y.mask(np.any([(x >= 16) & (x <= 19) for x in h], axis=0)).values


def senales(t, c, modelo):
    m = movimientos(c)
    p, z = probabilidad(modelo, variables(t, m, c)), m["propio3"].values
    hora = t // 3600 % 24
    return {"modelo 5 min": np.where(p >= .6, 1, np.where(p <= .4, -1, 0)),
            "contra 3 velas, 00-04 UTC": np.where((np.abs(z) > 2) & (hora < 4), -np.sign(z), 0)}


def texto(t, s, y, a, b):
    q = (t >= a) & (t < b) & (s != 0) & np.isfinite(y)
    g = s[q] * y[q]
    d = pd.DataFrame({"g": g > 0, "n": g != 0, "dia": t[q] // 86400}).groupby("dia").sum()
    n = int(d["n"].sum())
    if n < 2:
        return f"n={n}"
    wr = d["g"].sum() / n
    ee = np.sqrt(((d["g"] - wr * d["n"]) ** 2).sum() * len(d) / max(len(d) - 1, 1)) / n
    pago = np.where(g > 0, PAGO, np.where(g < 0, -1.0, 0.0))
    ses = pago[:len(pago) // 20 * 20].reshape(-1, 20).sum(axis=1)
    fin = f" | sesiones de 20: {len(ses)}, positivas {100 * (ses > 0).mean():.0f}%, media {ses.mean():+.2f}" if len(ses) else ""
    return f"n={n} acierto={100 * wr:.2f}% limite={100 * (wr - 1.645 * ee):.2f}%{fin}"


def descargar(conexion, estado, nombre, desde):
    """Velas de 1 minuto hacia atras, de 1000 en 1000."""
    velas, fin, fallos = {}, int(time.time()) // 60 * 60, 0
    while fin > desde and fallos < 6:
        lote = estado.Iq.get_candles(nombre, 60, 1000, fin)
        nuevas = {int(x["from"]): (float(x["open"]), float(x["close"])) for x in lote or [] if int(x["from"]) < fin}
        if not nuevas:
            fallos += 1
            time.sleep(2)
            if not estado.Iq.check_connect():
                conexion.reconectar_iq(intentos=3, forzar=True)
            continue
        fallos = 0
        velas.update(nuevas)
        fin = min(nuevas)
        if len(velas) // 1000 % 20 == 0:
            print("  ", nombre, len(velas), "velas, hasta", pd.Timestamp(fin, unit="s"), flush=True)
    if not velas:
        raise SystemExit(f"IQ no entrego velas de {nombre}")
    print("  ", nombre, "TOTAL", len(velas), "desde", pd.Timestamp(min(velas), unit="s"), "(INCOMPLETO)" if fin > desde else "", flush=True)
    return pd.DataFrame.from_dict(velas, orient="index", columns=["open", "close"]).sort_index()


def informe(t, c, o, modelo):
    y, y1 = resultado(t, c.iloc[:, 0], o), resultado(t, c.iloc[:, 0], o, 1)
    print("Hace falta acertar mas de %.2f%% con pago del 89%%." % (100 / (1 + PAGO)))
    for nombre, s in senales(t, c, modelo).items():
        print("\n" + nombre)
        print("  desde 1 jul       ", texto(t, s, y, DESDE, t[-1] + 1))
        print("  NUEVO desde 14 nov", texto(t, s, y, NUEVO, t[-1] + 1))
        print("  nuevo, 1 min tarde", texto(t, s, y1, NUEVO, t[-1] + 1))
        for mes in pd.period_range(pd.Timestamp(t[0], unit="s"), pd.Timestamp(t[-1], unit="s"), freq="M"):
            print("   ", mes, texto(t, s, y, int(mes.start_time.timestamp()), int((mes + 1).start_time.timestamp())))


def main():
    import conexion
    import estado

    conexion.conectar()
    if estado.Iq.get_balance_mode() != "PRACTICE":
        raise SystemExit("BLOQUEADO: la cuenta no es PRACTICE.")
    turbo = ((estado.Iq.get_all_init_v2(timeout=15) or {}).get("turbo") or {}).get("actives") or {}
    for x in turbo.values():
        if str(x.get("name", "")).endswith("EURGBP-op"):
            opcion = x.get("option") or {}
            print("EURGBP-op turbo | abierto:", x.get("enabled"), "| paga:", 100 - (opcion.get("profit") or {}).get("commission", 100),
                  "% | vencimientos:", json.dumps(opcion.get("expiration_times") or opcion.get("count"))[:200])
    velas = {n: descargar(conexion, estado, n, DESDE) for n in SERIES}
    pd.concat(velas, axis=1).to_csv(RAIZ / "velas_iq_eurgbp.csv")
    t = np.arange(DESDE, max(v.index.max() for v in velas.values()) + 60, 60)
    c = np.log(pd.DataFrame({n: v["close"].reindex(t) for n, v in velas.items()}))
    modelo = json.loads((RAIZ / "modelos_experimentales" / "eurgbp_5min_v1.json").read_text(encoding="utf8"))
    informe(t, c, np.log(velas[SERIES[0]]["open"].reindex(t)), modelo)


if __name__ == "__main__":
    main()
