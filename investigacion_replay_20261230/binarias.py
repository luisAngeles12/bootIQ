"""PROTOCOLO_BINARIAS_OTC_20261230.md: binarias reales y OTC con vencimientos de 1 a 60 minutos.

Uso: binarias.py GRUPO MINUTOS             TRAIN y VALIDACION
     binarias.py GRUPO MINUTOS --final A,B N  abre FINAL; N = total de pruebas que avanzaron
"""
import sys

import numpy as np
import pandas as pd

import minuto_binario as mb

T, D = mb.T, mb.D
REAL = (T("2026-01-01"), T("2026-07-01"), T("2026-12-01"))
GRUPO = {  # ruta, pago, (VALIDACION, FINAL, FIN)
    "forex": (D + "/forex/forex.parquet", .87, REAL),
    "materias": (D + "/forex/materias.parquet", .87, REAL),
    "indices": (D + "/forex/indices.parquet", .87, REAL),
    "cripto": (D + "/binance_1m.parquet", .82, (T("2026-05-01"), T("2026-09-01"), T("2026-12-01"))),
    "otc": (D + "/velas.parquet", .85, (T("2026-07-10"), T("2026-08-28"), T("2026-10-03"))),
}


def agrupar(v, minutos):
    """Velas de `minutos`. y: direccion de la vela siguiente. y2: igual entrando un minuto tarde."""
    if minutos == 1:
        return mb.preparar(v)
    paso = 60 * minutos
    v = v.sort_values(["activo", "from"], ignore_index=True)
    b = v["from"] // paso * paso
    v["tarde"] = v["close"].where(v["from"] == b)  # cierre del primer minuto = precio un minuto despues
    f = {"open": ("open", "first"), "close": ("close", "last"), "max": ("max", "max"), "min": ("min", "min"),
         "volume": ("volume", "sum"), "tarde": ("tarde", "first"), "n": ("close", "size")}
    if "taker" in v:
        f["taker"] = ("taker", "sum")
    w = v.groupby(["activo", b]).agg(**f).reset_index()
    g = w.groupby("activo")
    vale = (g["from"].shift(-1) == w["from"] + paso) & (g["n"].shift(-1) >= .8 * minutos) & (w["n"] >= .8 * minutos)
    for col, origen in (("y", "open"), ("y2", "tarde")):
        w[col] = np.sign(w["close"] - w[origen]).groupby(w["activo"]).shift(-1).where(vale)
    return w


def cargar(grupo, minutos, limite):
    v = pd.read_parquet(GRUPO[grupo][0], filters=[("from", "<", limite)])
    if grupo == "otc":
        v = v[v["activo"].str.contains("OTC")].drop_duplicates(["activo", "from"])
    if minutos == 1 and grupo in ("forex", "materias", "indices"):
        v = v[v["from"] >= T("2025-01-01")]
    w = agrupar(v[[c for c in ("activo", "from", "open", "close", "max", "min", "volume", "taker") if c in v]].copy(), minutos)
    if grupo in ("forex", "materias", "indices"):
        # la vela que se predice no puede tocar la franja del cierre de Nueva York
        for t in (w["from"], w["from"] + 60 * minutos, w["from"] + 120 * minutos - 60):
            h = pd.to_datetime(t, unit="s", utc=True).dt.tz_convert("America/New_York").dt.hour
            w.loc[h.between(16, 19), ["y", "y2"]] = np.nan
    return w


def senales(w, valida, solo=None):
    s = mb.reglas(w)
    if solo is None or "modelo" in solo:
        X = mb.variables(w)
        p = mb.senal_modelo(w, X, valida, por_dias=True)
        s["modelo"] = (p >= mb.UMBRAL).astype(int) - (p <= 1 - mb.UMBRAL).astype(int)
    return s


def avanza(a, b, tarde, eq, minutos):
    return (min(a["n"], b["n"]) >= mb.MINIMO and a["wr"] > eq and b["li"] > eq and (minutos == 1 or tarde["wr"] > eq))


if __name__ == "__main__":
    grupo, minutos = sys.argv[1], int(sys.argv[2])
    _, mb.PAGO, (VALIDA, FINAL, FIN) = GRUPO[grupo]
    eq = 100 / (1 + mb.PAGO)
    solo = sys.argv[4].split(",") if "--final" in sys.argv else None
    w = cargar(grupo, minutos, FIN if solo else FINAL)
    s = senales(w, VALIDA, solo)
    et = f"{grupo:8s} {minutos:2d}m"
    if solo:
        for k in solo:
            m = mb.medir(w, s[k], FINAL, FIN, alfa=.05 / int(sys.argv[5]))
            print(et, f"{k:19s} FINAL", mb.texto(m), "tarde", mb.texto(mb.medir(w, s[k], FINAL, FIN, "y2")),
                  "CONFIRMADA" if m["n"] >= mb.MINIMO and m["li"] > eq else "NO CONFIRMADA")
        sys.exit()
    for k, x in s.items():
        a, b, c = mb.medir(w, x, 0, VALIDA), mb.medir(w, x, VALIDA, FINAL), mb.medir(w, x, VALIDA, FINAL, "y2")
        print(et, f"{k:19s} TR {mb.texto(a)} | VA {mb.texto(b)} | tarde {c['wr']:5.2f}{' << AVANZA' if avanza(a, b, c, eq, minutos) else ''}", flush=True)
