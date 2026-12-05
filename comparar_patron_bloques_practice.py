"""Comparación causal exploratoria de UNA regla congelada entre bloques PRACTICE.

Lee informes completos de 20 operaciones previamente ejecutadas y cerradas.
Nunca envía órdenes, entrena memoria ni modifica la selección LIVE.
El primer informe es TRAIN: selecciona la categoría de acción del precio
con peor PnL observado (mínimo 4 casos); los informes posteriores son TEST.
No usa resultados TEST para cambiar la regla ni publica datos privados.
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


def _tiempo(raw):
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise ValueError("FECHA_INVALIDA")
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("FECHA_NO_UTC")
    return dt.astimezone(timezone.utc)


def _metricas(operaciones):
    n = len(operaciones)
    ganadas = sum(op["pnl"] > 0 for op in operaciones)
    neto = sum(op["pnl"] for op in operaciones)
    minutos = {
        (op["activo"], op["fecha"].replace(second=0, microsecond=0))
        for op in operaciones
    }
    return {
        "n": n, "ganadas": ganadas, "perdidas": n - ganadas,
        "winrate_pct": round(100 * ganadas / n, 2) if n else None,
        "neto": round(neto, 2),
        "expectativa": round(neto / n, 4) if n else None,
        "minutos_instrumento_distintos": len(minutos),
        "solapamientos_mismo_minuto_instrumento": n - len(minutos),
    }


def _validar_bloque(bloque, ids_globales):
    if bloque.get("estado") != "BLOQUE_20_CERRADO" or bloque.get("modo") != "PRACTICE":
        raise ValueError("BLOQUE_NO_CERRADO_PRACTICE")
    operaciones = bloque.get("operaciones")
    if not isinstance(operaciones, list) or len(operaciones) != 20:
        raise ValueError("BLOQUE_NO_TIENE_20_CIERRES")
    procesadas = []
    ids_local = set()
    for op in operaciones:
        oid = str(op.get("order_id") or "").strip()
        if not oid or oid in ids_local or oid in ids_globales:
            raise ValueError("ORDER_ID_REPETIDO_O_VACIO")
        ids_local.add(oid)
        if (str(op.get("modo_cuenta_configurado") or "").upper() != "PRACTICE"
                or str(op.get("estado") or "").upper() != "CERRADA"
                or str(op.get("estado_operacion") or "").upper()
                not in {"OPERADA_DIRECTA", "OPERADA_PROTOCOLO"}):
            raise ValueError("OPERACION_NO_VERIFICABLE")
        try:
            pnl = float(op.get("resultado"))
        except (TypeError, ValueError, OverflowError):
            raise ValueError("PNL_INVALIDO")
        if not math.isfinite(pnl) or pnl == 0:
            raise ValueError("PNL_INVALIDO_O_EMPATE")
        activo = str(op.get("activo") or "").strip().upper()
        if not activo:
            raise ValueError("ACTIVO_AUSENTE")
        procesadas.append({
            "fecha": _tiempo(op.get("fecha")),
            "oid": oid, "pnl": pnl, "activo": activo,
            "accion_precio": str(op.get("accion_precio") or "").upper().strip(),
        })
    if _metricas(procesadas)["neto"] != round(float(bloque["resultado"]["neto"]), 2):
        raise ValueError("PNL_NO_COINCIDE_CON_REPORTE")
    ids_globales.update(ids_local)
    return sorted(procesadas, key=lambda op: (op["fecha"], op["oid"]))


def comparar_bloques(bloques, minimo_train=4):
    if minimo_train < 4:
        raise ValueError("MINIMO_TRAIN_4")
    if len(bloques) < 2:
        return {
            "estado": "FALTA_TEST_INDEPENDIENTE", "bloques_disponibles": len(bloques),
            "autoriza_operaciones": False,
        }
    ids = set()
    grupos = [_validar_bloque(bloque, ids) for bloque in bloques]
    for anterior, posterior in zip(grupos, grupos[1:]):
        if anterior[-1]["fecha"] >= posterior[0]["fecha"]:
            raise ValueError("BLOQUES_SOLAPADOS_O_DESORDENADOS")
    train, test = grupos[0], [op for bloque in grupos[1:] for op in bloque]
    categorias = defaultdict(list)
    for op in train:
        if op["accion_precio"] not in {"", "SIN_DATO", "SIN_DATOS"}:
            categorias[op["accion_precio"]].append(op)
    candidatas = [
        (sum(op["pnl"] for op in ops), categoria, len(ops))
        for categoria, ops in categorias.items() if len(ops) >= minimo_train
    ]
    candidatas.sort(key=lambda item: (item[0], item[1]))
    if not candidatas:
        return {
            "estado": "SIN_CATEGORIAS_TRAIN_CON_MUESTRA",
            "train": _metricas(train), "test": _metricas(test),
            "autoriza_operaciones": False,
        }
    _, categoria, n_train = candidatas[0]
    train_excluidas = [x for x in train if x["accion_precio"] == categoria]
    test_excluidas = [x for x in test if x["accion_precio"] == categoria]
    train_restantes = [x for x in train if x["accion_precio"] != categoria]
    test_restantes = [x for x in test if x["accion_precio"] != categoria]
    retornos = []
    for i, bloque in enumerate(grupos[1:], start=2):
        excluidas = [x for x in bloque if x["accion_precio"] == categoria]
        restantes = [x for x in bloque if x["accion_precio"] != categoria]
        retornos.append({
            "bloque_numero": i,
            "baseline": _metricas(bloque),
            "excluidas": _metricas(excluidas),
            "restantes_observadas": _metricas(restantes),
        })
    return {
        "estado": "HIPOTESIS_CONGELADA_EVALUADA_SOLO_LECTURA",
        "criterio_train": "PEOR_PNL_CATEGORIA_ACCION_PRECIO_N_MIN_4",
        "categoria_congelada": categoria, "muestra_train_categoria": n_train,
        "train_baseline": _metricas(train),
        "train_categoria": _metricas(train_excluidas),
        "train_restantes": _metricas(train_restantes),
        "test_baseline": _metricas(test),
        "test_categoria": _metricas(test_excluidas),
        "test_restantes": _metricas(test_restantes),
        "test_por_bloque": retornos,
        "delta_neto_test_observado_sin_categoria": round(
            _metricas(test_restantes)["neto"] - _metricas(test)["neto"], 2
        ),
        "limitaciones": [
            "La hipotesis se escogio despues de observar TRAIN; requiere replicacion.",
            "PnL de operaciones restantes es observacional, no PnL contrafactual del bot.",
            "Al omitir entradas puede cambiar el conjunto futuro de operaciones.",
            "No hay prueba de mejora estadistica ni fills nuevos.",
        ],
        "cambios_en_selector": False,
        "autoriza_operaciones": False,
        "memoria_productiva_modificada": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("informes", nargs="+", help="Informes completos cronologicos de bloques PRACTICE")
    args = parser.parse_args()
    bloques = []
    for ruta in args.informes:
        with Path(ruta).open(encoding="utf-8-sig") as archivo:
            bloques.append(json.load(archivo))
    print(json.dumps(comparar_bloques(bloques), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
