"""Sombra en vivo de EURGBP a 5 minutos con precios y pagos de IQ. PROTOCOLO_SOMBRA_EURGBP_20261230.md

Solo lectura en PRACTICE: no envia ordenes. Guarda en sombra_eurgbp_5min.csv y se puede cortar (Ctrl+C) y reanudar.
Uso: python sombra_eurgbp_5min.py            registrar
     python sombra_eurgbp_5min.py resumen    ver lo acumulado, sin conectarse
"""
import json
import sys
import time

import numpy as np
import pandas as pd

import probar_eurgbp_iq_practice as p

CSV = p.RAIZ / "sombra_eurgbp_5min.csv"
COLUMNAS = ["vela", "estrategia", "lado", "segundo", "precio", "abierto", "pago", "cierre", "gana"]
MINUTOS, ESPERA_MAXIMA = 1700, 10


def actualizar(iq, velas, cuantas=10):
    """Anade las ultimas velas de cada serie. Devuelve False si alguna no respondio."""
    for n in p.SERIES:
        lote = iq.get_candles(n, 60, cuantas, int(time.time()))
        if not lote:
            return False
        velas[n].update({int(x["from"]): (float(x["open"]), float(x["close"])) for x in lote})
    return True


def senales_de(velas, vela, modelo):
    """{estrategia: +1/-1} con lo conocido al cierre de `vela`; vacio si falta esa vela o toca el cierre de Nueva York."""
    if any(vela not in velas[n] for n in p.SERIES):
        return {}
    horas = pd.to_datetime([vela, vela + 60, vela + 300], unit="s", utc=True).tz_convert("America/New_York").hour
    if ((horas >= 16) & (horas <= 19)).any():
        return {}
    t = np.arange(vela - 60 * (MINUTOS - 1), vela + 60, 60)
    c = np.log(pd.DataFrame({n: [velas[n].get(int(k), (np.nan, np.nan))[1] for k in t] for n in p.SERIES}, index=t))
    m = p.movimientos(c)
    X = p.variables(t, m, c)
    hora, z, pr = vela // 3600 % 24, m["propio3"].iloc[-1], p.probabilidad(modelo, X[-1:])[0]
    s = {"modelo 5 min": 1 if pr >= .6 else -1 if pr <= .4 else 0,
         "contra 3 velas, 00-04 UTC": int(-np.sign(z)) if abs(z) > 2 and hora < 4 else 0}
    return {k: v for k, v in s.items() if v}


def turbo(iq):
    """Datos del turbo EURGBP-op: (abierto, pago, opcion completa)."""
    activos = ((iq.get_all_init_v2(timeout=5) or {}).get("turbo") or {}).get("actives") or {}
    for x in activos.values():
        if str(x.get("name", "")).endswith("EURGBP-op"):
            o = x.get("option") or {}
            comision = (o.get("profit") or {}).get("commission")
            return bool(x.get("enabled") and not x.get("is_suspended")), None if comision is None else 100 - comision, o
    return False, None, {}


def cerrar(filas, velas):
    """Resultado de las senales vencidas: cierre de la quinta vela contra el precio de entrada."""
    eg, n = velas[p.SERIES[0]], 0
    ultima = max(eg)
    for f in filas:
        fin = f["vela"] + 300
        if f["gana"] == "" and fin in eg and ultima > fin:
            f["cierre"] = eg[fin][1]
            f["gana"] = int(np.sign(round(f["cierre"] - f["precio"], 7)) * f["lado"])
            n += 1
    return n


def resumen(filas):
    v = pd.DataFrame(filas, columns=COLUMNAS)
    v = v[v["gana"].astype(str) != ""]
    lineas = []
    for nombre, x in v.groupby("estrategia"):
        for que, y in (("todas", x), ("comprables", x[x["abierto"].astype(bool) & x["pago"].notna() & (x["segundo"] <= ESPERA_MAXIMA)])):
            g = y["gana"].astype(int)
            n, wr = int((g != 0).sum()), 100 * (g > 0).sum() / max((g != 0).sum(), 1)
            pago = y["pago"].astype(float).mean()
            minimo = "" if que == "todas" or not n else f" | pago medio {pago:.0f}% | minimo {10000 / (100 + pago):.1f}%"
            lineas.append(f"  {nombre} | {que}: {n} de 430, acierto {wr:.1f}%{minimo}" if que == "comprables" else f"  {nombre} | {que}: {n}, acierto {wr:.1f}%")
    return "\n".join(lineas) or "  sin senales cerradas"


def leer():
    if not CSV.exists():
        return []
    v = pd.read_csv(CSV)
    v["gana"] = [("" if pd.isna(x) else int(x)) for x in v["gana"]]
    return v.to_dict("records")


def guardar(filas):
    tmp = CSV.with_suffix(".tmp")
    pd.DataFrame(filas, columns=COLUMNAS).to_csv(tmp, index=False)
    tmp.replace(CSV)


def main():
    import conexion
    import estado

    conexion.conectar()
    if estado.Iq.get_balance_mode() != "PRACTICE":
        raise SystemExit("BLOQUEADO: la cuenta no es PRACTICE.")
    modelo = json.loads((p.RAIZ / "modelos_experimentales" / "eurgbp_5min_v1.json").read_text(encoding="utf8"))
    abierto, pago, opcion = turbo(estado.Iq)
    print("EURGBP-op turbo | abierto:", abierto, "| paga:", pago, "| datos:", json.dumps(opcion)[:600])
    reloj = time.time() - estado.Iq.get_server_timestamp()
    print(f"Reloj del PC menos reloj de IQ: {reloj:+.1f} s")
    if abs(reloj) > 3:
        raise SystemExit("Sincroniza la hora de Windows (Configuracion > Hora > Sincronizar ahora) y vuelve a ejecutar.")
    desde = int(time.time()) - 60 * MINUTOS
    velas = {n: {int(k): (a, b) for k, a, b in p.descargar(conexion, estado, n, desde).itertuples()} for n in p.SERIES}
    filas, hechas = leer(), 0
    print("Sombra en marcha, sin ordenes. Senales guardadas:", len(filas), "| Ctrl+C para parar", flush=True)
    while True:
        time.sleep(60 - time.time() % 60 + .5)
        vela = int(time.time()) // 60 * 60 - 60
        if not actualizar(estado.Iq, velas):
            if not estado.Iq.check_connect():
                conexion.reconectar_iq(intentos=3, forzar=True)
                if estado.Iq.get_balance_mode() != "PRACTICE":
                    raise SystemExit("BLOQUEADO: la cuenta no es PRACTICE.")
            actualizar(estado.Iq, velas, 100)
        leida, ahora = time.time(), velas[p.SERIES[0]].get(vela + 60)
        s = senales_de(velas, vela, modelo) if ahora and leida < vela + 120 else {}
        if s:
            abierto, pago, _ = turbo(estado.Iq)
            for nombre, lado in s.items():
                filas.append(dict(zip(COLUMNAS, (vela, nombre, lado, round(leida - vela - 60, 1), ahora[1], abierto, pago, "", ""))))
                print(pd.Timestamp(vela + 60, unit="s"), "UTC |", nombre, "| CALL" if lado > 0 else "| PUT", "| abierto:", abierto, "| paga:", pago, flush=True)
        cerradas = cerrar(filas, velas)
        if s or cerradas:
            guardar(filas)
        hechas += 1
        if cerradas or hechas % 60 == 0:
            print(pd.Timestamp(vela + 60, unit="s"), "UTC\n" + resumen(filas), flush=True)
        for n in p.SERIES:
            for k in [k for k in velas[n] if k < vela - 60 * MINUTOS]:
                del velas[n][k]


if __name__ == "__main__":
    if sys.argv[1:] == ["resumen"]:
        print(resumen(leer()))
        sys.exit()
    try:
        main()
    except KeyboardInterrupt:
        print("\nParada. Acumulado:\n" + resumen(leer()))
