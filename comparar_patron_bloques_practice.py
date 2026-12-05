"""Comparación descriptiva exploratoria de UNA regla congelada entre bloques PRACTICE.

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
    # Para incertidumbre usar UNA observación por minuto global (no por
    # activo): señales simultáneas pueden compartir el mismo shock.
    por_minuto = {}
    for op in sorted(operaciones, key=lambda x: (x["fecha"], x["oid"])):
        minuto = op["fecha"].replace(second=0, microsecond=0)
        por_minuto.setdefault(minuto, op)
    independientes = list(por_minuto.values())
    ni = len(independientes)
    wi = sum(op["pnl"] > 0 for op in independientes)
    wilson = None
    if ni:
        z = 1.96
        p = wi / ni
        den = 1 + z * z / ni
        wilson = (p + z * z / (2 * ni) -
                  z * math.sqrt(p * (1 - p) / ni + z * z / (4 * ni * ni))) / den
    ganancia = sum(op["pnl"] for op in operaciones if op["pnl"] > 0)
    perdida = -sum(op["pnl"] for op in operaciones if op["pnl"] < 0)
    return {
        "n": n, "ganadas": ganadas, "perdidas": n - ganadas,
        "winrate_pct": round(100 * ganadas / n, 2) if n else None,
        "neto": round(neto, 2),
        "expectativa": round(neto / n, 4) if n else None,
        "minutos_independientes": ni,
        "aciertos_por_minuto": wi,
        "wilson_inferior_95_pct": round(wilson * 100, 2) if wilson is not None else None,
        "simultaneas_mismo_minuto": n - ni,
        "payout_observado_win_loss": (
            round(ganancia / ganadas / (perdida / (n - ganadas)), 4)
            if ganadas and (n - ganadas) and perdida > 0 else None
        ),
        "profit_factor_observado": round(ganancia / perdida, 4) if perdida else None,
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
            "origen_autoridad": str(op.get("origen_autoridad") or "").upper().strip() or "SIN_DATO",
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
    origen_train = Counter(op["origen_autoridad"] for op in train)
    origen_test = Counter(op["origen_autoridad"] for op in test)
    # Los cierres autorizados por bootstrap sin historial NO validan la
    # seleccion estadistica normal del Cerebro V3. Además, un cambio de
    # autoridad entre periodos invalida la comparación causal propuesta.
    origenes = set(origen_train) | set(origen_test)
    if len(origenes) > 1:
        return {
            "estado": "AUTORIDADES_NO_COMPARABLES",
            "origenes_train": dict(sorted(origen_train.items())),
            "origenes_test": dict(sorted(origen_test.items())),
            "train_baseline": _metricas(train),
            "test_baseline": _metricas(test),
            "autoriza_operaciones": False,
            "cambios_en_selector": False,
            "demostracion_mejora_rentabilidad": False,
        }
    origen_unico = next(iter(origenes))
    evidencia_cerebro_v3 = (
        origen_unico not in {"SIN_DATO", "BOOTSTRAP_PRACTICE_SIN_HISTORIAL"}
    )
    categorias = defaultdict(list)
    for op in train:
        if op["accion_precio"] not in {"", "SIN_DATO", "SIN_DATOS"}:
            categorias[op["accion_precio"]].append(op)
    candidatas = [
        (sum(op["pnl"] for op in ops), categoria, len(ops))
        for categoria, ops in categorias.items() if len(ops) >= minimo_train
    ]
    # "Menor PnL" NO equivale a "perdedor": una cohorte con +10
    # frente a otra con +300 no justifica recomendar excluir la primera.
    # Tampoco se elige un filtro desde TEST para fabricar una mejora.
    candidatas.sort(key=lambda item: (item[0], item[1]))
    if not candidatas or candidatas[0][0] >= 0:
        return {
            "estado": (
                "SIN_CATEGORIAS_TRAIN_CON_MUESTRA" if not candidatas
                else "SIN_CATEGORIA_PERDEDORA_EN_TRAIN"
            ),
            "train": _metricas(train), "test": _metricas(test),
            "hipotesis_descartada_por_falta_de_perdida": bool(candidatas),
            "autoriza_operaciones": False,
            "cambios_en_selector": False,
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
    por_dia = defaultdict(list)
    for op in test:
        por_dia[op["fecha"].date().isoformat()].append(op)
    jornadas = []
    for dia, ops in sorted(por_dia.items()):
        elegidas = [x for x in ops if x["accion_precio"] == categoria]
        jornadas.append({
            "fecha_utc": dia,
            "baseline": _metricas(ops),
            "categoria": _metricas(elegidas),
            "restantes_observadas": _metricas(
                [x for x in ops if x["accion_precio"] != categoria]
            ),
        })
    return {
        "estado": "HIPOTESIS_CONGELADA_EVALUADA_SOLO_LECTURA",
        "criterio_train": "PEOR_PNL_CATEGORIA_ACCION_PRECIO_N_MIN_4",
        "origenes_train": dict(sorted(origen_train.items())),
        "origenes_test": dict(sorted(origen_test.items())),
        "autoridad_comparable": True,
        "procedencia_aporta_evidencia_del_cerebro_v3": evidencia_cerebro_v3,
        "categoria_congelada": categoria, "muestra_train_categoria": n_train,
        "train_baseline": _metricas(train),
        "train_categoria": _metricas(train_excluidas),
        "train_restantes": _metricas(train_restantes),
        "test_baseline": _metricas(test),
        "test_categoria": _metricas(test_excluidas),
        "test_restantes": _metricas(test_restantes),
        "test_por_bloque": retornos,
        "test_por_dia_utc": jornadas,
        "numero_dias_test": len(jornadas),
        "replica_direccion_del_deterioro_en_cada_bloque": (
            len(retornos) >= 2
            and all(
                r["excluidas"]["n"] >= minimo_train
                and r["excluidas"]["neto"] < 0
                for r in retornos
            )
        ),
        "demostracion_mejora_rentabilidad": False,
        "delta_neto_test_observado_sin_categoria": round(
            _metricas(test_restantes)["neto"] - _metricas(test)["neto"], 2
        ),
        "limitaciones": [
            "La hipotesis se escogio despues de observar TRAIN; requiere replicacion.",
            "PnL de operaciones restantes es observacional, no PnL contrafactual del bot.",
            "Al omitir entradas puede cambiar el conjunto futuro de operaciones.",
            "El intervalo Wilson es descriptivo con una observacion por minuto; no corrige correlacion entre dias.",
            "Las ordenes autorizadas por bootstrap no acreditan el rendimiento del selector normal V3.",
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
