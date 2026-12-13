"""Comparacion reutilizable BASE, MECHA V1, V2, V3 y V4. Solo lectura."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from estrategias_contexto_fresco import rechazo_zona
from estrategia_rechazo_mecha_v1 import rechazo_mecha
from estrategia_rechazo_mecha_v2 import rechazo_mecha_v2
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_rechazo_mecha_v3 import rechazo_mecha_v3
from estrategia_rechazo_mecha_v4 import rechazo_mecha_v4


def resumen(c):
    w = c["WIN"]
    l = c["LOSS"]
    f = c["FLAT"]
    binarios = w + l
    return {
        "WIN": w,
        "LOSS": l,
        "FLAT": f,
        "WR": round(100 * w / binarios, 2) if binarios else None,
        "PNL83": round(.83 * w - l, 2),
        "PNL75": round(.75 * w - l, 2),
        "N": w+l+f,
        "EV83": round((.83*w-l)/(w+l+f), 5) if w+l+f else None,
        "EV75": round((.75*w-l)/(w+l+f), 5) if w+l+f else None,
    }


def comparar(velas):
    total = defaultdict(Counter)
    dias = defaultdict(Counter)
    for i in range(24, len(velas)):
        contexto = velas[i-24:i]
        siguiente = velas[i]
        if any(b["from"] - a["from"] != 60
               for a, b in zip(contexto, contexto[1:] + [siguiente])):
            continue
        estado = diagnosticar_contexto(contexto)["estado"]
        if estado in ("SUCIO", "CAOTICO"):
            continue
        estrategias = (
            ("BASE", rechazo_zona(contexto, estado)),
            ("MECHA_V1", rechazo_mecha(contexto)),
            ("MECHA_V2", rechazo_mecha_v2(contexto)),
            ("MECHA_V3", rechazo_mecha_v3(contexto)),
            ("MECHA_V4", rechazo_mecha_v4(contexto)),
        )
        for nombre, r in estrategias:
            direccion = r["direccion"]
            if not direccion:
                continue
            delta = siguiente["close"] - siguiente["open"]
            resultado = (
                "FLAT" if delta == 0
                else "WIN" if (delta > 0) == (direccion == "call")
                else "LOSS"
            )
            total[nombre][resultado] += 1
            total[nombre + ":" + direccion][resultado] += 1
            dias[nombre + ":" + str(siguiente["from"] // 86400)][resultado] += 1
    return total, dias


def main():
    for carpeta in (
        "data_backtest_investigacion",
        "data_prospectiva_desarrollo_v1",
    ):
        archivos = sorted(Path(carpeta).glob("*.csv"))
        if not archivos:
            raise FileNotFoundError(carpeta)
        total = defaultdict(Counter)
        dias = defaultdict(Counter)
        print("\n====", carpeta, "====")
        for archivo in archivos:
            with archivo.open(encoding="utf-8-sig", newline="") as f:
                velas = [
                    {
                        "from": int(r["from"]),
                        "end": int(r["from"]) + 60,
                        "open": float(r["open"]),
                        "close": float(r["close"]),
                        "high": float(r["max"]),
                        "low": float(r["min"]),
                    }
                    for r in csv.DictReader(f)
                ]
            local, diario = comparar(velas)
            for k, c in local.items():
                total[k].update(c)
            for k, c in diario.items():
                dias[k].update(c)
            print(
                archivo.name,
                json.dumps({
                    k: resumen(local[k])
                    for k in ("BASE", "MECHA_V1", "MECHA_V2", "MECHA_V3", "MECHA_V4")
                }),
            )
        for k in (
            "BASE", "MECHA_V1", "MECHA_V2", "MECHA_V3", "MECHA_V4",
            "BASE:call", "BASE:put",
            "MECHA_V1:call", "MECHA_V1:put",
            "MECHA_V2:call", "MECHA_V2:put",
            "MECHA_V3:call", "MECHA_V3:put",
            "MECHA_V4:call", "MECHA_V4:put",
        ):
            print(k, json.dumps(resumen(total[k])))
        for k, c in sorted(dias.items()):
            print("DIA", k, json.dumps(resumen(c)))
    print("FIN: PROXY SIN BROKER; NO VALIDACION INDEPENDIENTE")


if __name__ == "__main__":
    main()
