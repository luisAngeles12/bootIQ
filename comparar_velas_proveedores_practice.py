"""Comparacion exploratoria OHLC M1 entre broker y proveedor externo.
Solo lectura; no importa el bot, no envia ordenes ni autoriza memoria.
"""
import argparse
import csv
import json
from decimal import Decimal
from pathlib import Path


def cargar(ruta):
    with Path(ruta).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def indexar(filas):
    resultado = {}
    for fila in filas:
        activo = str(fila.get("activo") or "").strip().upper()
        tiempo = Decimal(str(fila.get("from", "")))
        if not activo or not tiempo.is_finite() or tiempo <= 0 or tiempo % 60:
            raise ValueError("IDENTIDAD_O_TIMESTAMP_M1_INVALIDO")
        valores = tuple(Decimal(str(fila[k])) for k in ("open", "high" if "high" in fila else "max", "low" if "low" in fila else "min", "close"))
        if not all(x.is_finite() for x in valores):
            raise ValueError("OHLC_NO_FINITO")
        o, h, l, c = valores
        if not l <= min(o, c) <= max(o, c) <= h:
            raise ValueError("OHLC_INVALIDO")
        clave = (activo, int(tiempo))
        if clave in resultado:
            raise ValueError("VELA_DUPLICADA")
        resultado[clave] = valores
    if not resultado:
        raise ValueError("DATASET_VACIO")
    return resultado


def comparar(broker, externo):
    a, b = indexar(broker), indexar(externo)
    comunes = a.keys() & b.keys()
    def signo(v):
        return (v[3] > v[0]) - (v[3] < v[0])
    grupos = {}
    for activo in sorted({k[0] for k in a.keys() | b.keys()}):
        ka = {k for k in a if k[0] == activo}
        kb = {k for k in b if k[0] == activo}
        ks = ka & kb
        n = len(ks)
        grupos[activo] = {
            "broker_n": len(ka), "externo_n": len(kb),
            "comunes": n, "solo_broker": len(ka- kb), "solo_externo": len(kb-ka),
            "ohlc_identicas": sum(a[k] == b[k] for k in ks),
            "direccion_distinta": sum(signo(a[k]) != signo(b[k]) for k in ks),
            "max_diferencia_absoluta_ohlc": {
                campo: str(max(abs(a[k][i]-b[k][i]) for k in ks)) if n else None
                for i, campo in enumerate(("open", "high", "low", "close"))
            },
        }
    return {
        "modo": "COMPARACION_EXTERNA_EXPLORATORIA",
        "velas_comunes": len(comunes), "por_activo": grupos,
        "equivalencia_broker_certificada": False,
        "autoriza_operaciones": False,
        "memoria_productiva_modificada": False,
        "limitacion": "Coincidencia OHLC no acredita volumen, fill, payout, expiracion ni procedencia.",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("broker")
    p.add_argument("externo")
    args = p.parse_args()
    print(json.dumps(comparar(cargar(args.broker), cargar(args.externo)), indent=2))
