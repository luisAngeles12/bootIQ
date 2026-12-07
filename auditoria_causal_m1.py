"""Offline temporal audit for hypothetical M1 labels; no broker or persistent memory."""
import csv
import argparse
import json
from collections import Counter
from itertools import groupby
from datetime import datetime, timezone


def preparar_registros(rows):
    eventos = []
    vistos = set()
    for row in rows:
        raw = str(row["fecha_senal"]).strip()
        if not raw.isascii() or not raw.isdecimal():
            raise ValueError("FECHA_SENAL_INVALIDA")
        t = int(raw)
        if t <= 0 or t % 60 or t > 253402300739:
            raise ValueError("FECHA_M1_INVALIDA")
        activo = str(row["activo"]).strip().upper()
        if not activo:
            raise ValueError("ACTIVO_VACIO")
        clave = (t, activo)
        if clave in vistos:
            raise ValueError("REGISTRO_DUPLICADO")
        vistos.add(clave)
        resultado = str(row["resultado_hipotetico"]).strip().upper()
        if resultado not in {"WIN", "LOSS", "DRAW"}:
            raise ValueError("RESULTADO_INVALIDO")
        eventos.append((t, activo, t + 60, resultado))
    return sorted(eventos)


def auditar(rows):
    eventos = preparar_registros(rows)
    pendientes = []
    memoria = Counter()
    max_conocido = None
    predicciones = []
    for instante, grupo in groupby(eventos, key=lambda e: e[0]):
        restantes = []
        for evento in pendientes:
            if evento[2] < instante:
                memoria[evento[3]] += 1
                max_conocido = max(evento[2], max_conocido or 0)
            else:
                restantes.append(evento)
        pendientes = restantes
        lote = list(grupo)
        for t, activo, disponible, _ in lote:
            predicciones.append(dict(fecha_senal=t, activo=activo,
                                      resultado_disponible=disponible,
                                      muestra=sum(memoria.values()),
                                      max_resultado_conocido=max_conocido))
        pendientes.extend(lote)
    return predicciones


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True)
    args = parser.parse_args()
    with open(args.csv, newline="", encoding="utf-8-sig") as f:
        registros = auditar(csv.DictReader(f))
    print(json.dumps({"research_only": True, "label": "hipotetico_M1",
                      "availability": "inferred_signal_plus_60_requires_contiguous_M1",
                      "strict_cutoff": True, "n": len(registros),
                      "first": registros[0] if registros else None,
                      "last": registros[-1] if registros else None,
                      "violations": sum(r["max_resultado_conocido"] is not None
                                        and r["max_resultado_conocido"] >= r["fecha_senal"]
                                        for r in registros)}, indent=2))


if __name__ == "__main__":
    main()
