"""Evaluar una memoria TRAIN candidata contra VALIDACION, sin ordenes.

Recrea la memoria esperada con TRAIN en archivo temporal y compara bytes:
impide evaluar una memoria de procedencia no verificable como si fuese TRAIN.
El OOS solo se consulta; no realimenta la memoria ni habilita operaciones.
"""
import argparse
import csv
import hashlib
import json
import math
import tempfile
from collections import defaultdict
from pathlib import Path

from verificar_particion_train_valid_practice import verificar_particion


def _leer_csv(ruta):
    with Path(ruta).open(encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


def _hash_archivo(ruta):
    digest = hashlib.sha256()
    with Path(ruta).open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(65536), b""):
            digest.update(bloque)
    return digest.hexdigest()


def evaluar_candidata_oos(train, validacion, ruta_candidata):
    train = list(train)
    validacion = list(validacion)
    check = verificar_particion(train, validacion)
    if not check["apta_para_experimento_cronologico"]:
        raise ValueError("PARTICION_TEMPORAL_NO_APTA")
    if len(train) < 20 or len(validacion) < 20:
        raise ValueError("MUESTRA_INSUFICIENTE_20_POR_GRUPO")
    for row in train + validacion:
        if str(row.get("resultado_hipotetico") or "").strip().upper() not in {"WIN", "LOSS"}:
            raise ValueError("ETIQUETA_HIPOTETICA_AUSENTE_O_INVALIDA")

    # Solo se admite como candidata la memoria reproducible a partir de TRAIN.
    from motor_aprendizaje_historico import (
        generar_aprendizaje_desde_resultados,
        cargar_aprendizaje,
        evaluar_aprendizaje_historico,
        PRIOR_WINRATE,
    )
    with tempfile.TemporaryDirectory(prefix="bootiq_oos_") as temporal:
        esperado = Path(temporal) / "memoria_esperada.csv"
        generar_aprendizaje_desde_resultados(
            train, ruta=str(esperado), incluir_hipoteticos=True,
        )
        if _hash_archivo(esperado) != _hash_archivo(ruta_candidata):
            raise ValueError("CANDIDATA_NO_COINCIDE_CON_TRAIN")
    memoria = cargar_aprendizaje(ruta=str(ruta_candidata))
    if not memoria:
        raise ValueError("MEMORIA_CANDIDATA_VACIA")

    grupos = defaultdict(lambda: {"n": 0, "wins": 0, "losses": 0})
    fuentes = defaultdict(int)
    predicciones = []
    con_fuentes = 0
    sin_fuentes = 0
    for row in validacion:
        respuesta = evaluar_aprendizaje_historico(row, memoria=memoria)
        # No contar como cobertura utilizable una coincidencia generica
        # sin fuente principal: no puede sustentar una probabilidad V3.
        principal = respuesta.get("fuente_probabilidad_principal")
        principal_utilizable = (
            isinstance(principal, dict)
            and bool(str(principal.get("nivel") or "").strip())
            and bool(str(principal.get("clave") or "").strip())
        )
        usa_fuentes = (
            bool(respuesta.get("aprendizaje_encontrado"))
            and principal_utilizable
        )
        con_fuentes += int(usa_fuentes)
        sin_fuentes += int(not usa_fuentes)
        if not usa_fuentes:
            banda = "SIN_FUENTE"
        else:
            prob_valida = False
            try:
                prob = float(respuesta.get("probabilidad_estimada"))
            except (ValueError, TypeError, OverflowError):
                banda = "PROBABILIDAD_INVALIDA"
            else:
                if not math.isfinite(prob) or not 0 <= prob <= 100:
                    banda = "PROBABILIDAD_INVALIDA"
                else:
                    prob_valida = True
                    if prob < 40:
                        banda = "MENOR_40"
                    elif prob < 50:
                        banda = "40_A_49"
                    elif prob < 60:
                        banda = "50_A_59"
                    elif prob < 70:
                        banda = "60_A_69"
                    else:
                        banda = "70_O_MAS"
            if principal_utilizable:
                nivel = str(principal["nivel"])
                fuentes[nivel] += 1
                if prob_valida:
                    observado = int(
                        str(row["resultado_hipotetico"]).strip().upper()
                        == "WIN"
                    )
                    predicciones.append((prob / 100, observado))
        grupo = grupos[banda]
        grupo["n"] += 1
        if str(row["resultado_hipotetico"]).strip().upper() == "WIN":
            grupo["wins"] += 1
        else:
            grupo["losses"] += 1
    bandas = {}
    for banda, grupo in sorted(grupos.items()):
        n = grupo["n"]
        bandas[banda] = {
            **grupo,
            "winrate_observado_pct": round(100 * grupo["wins"] / n, 2),
        }
    brier_memoria = (
        sum((probabilidad - observado) ** 2
            for probabilidad, observado in predicciones) / len(predicciones)
        if predicciones else None
    )
    brier_prior = (
        sum((PRIOR_WINRATE / 100 - observado) ** 2
            for _, observado in predicciones) / len(predicciones)
        if predicciones else None
    )
    return {
        "modo": "EVALUACION_MEMORIA_OOS_NO_AUTORIZANTE",
        "train_registros": len(train),
        "validacion_registros": len(validacion),
        "separacion_temporal_verificada": True,
        "huella_memoria_coincide_con_train": True,
        "huella_sha256_memoria": _hash_archivo(ruta_candidata),
        "senales_con_fuente": con_fuentes,
        "senales_sin_fuente": sin_fuentes,
        "cobertura_pct": round(100 * con_fuentes / len(validacion), 2),
        "por_banda_probabilidad": bandas,
        "fuente_principal_por_nivel": dict(sorted(fuentes.items())),
        "calibracion_oos": {
            "n_con_fuente_principal": len(predicciones),
            "brier_memoria": round(brier_memoria, 6)
            if brier_memoria is not None else None,
            "brier_prior": round(brier_prior, 6)
            if brier_prior is not None else None,
            "mejora_brier_vs_prior": round(brier_prior - brier_memoria, 6)
            if brier_memoria is not None and brier_prior is not None else None,
            "mejora_calibracion_vs_prior": (
                brier_memoria < brier_prior
                if brier_memoria is not None and brier_prior is not None
                else None
            ),
        },
        "limitaciones": [
            "Los resultados hipoteticos no equivalen a ejecucion real.",
            "Cobertura y bandas no prueban rentabilidad ni causalidad.",
            "Un Brier mejor que el prior tampoco prueba una ventaja operativa.",
            "Se requiere validacion posterior independiente para cambios productivos.",
        ],
        "cambios_operativos_autorizados": False,
        "memoria_productiva_modificada": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train")
    parser.add_argument("validacion")
    parser.add_argument("candidata")
    args = parser.parse_args()
    reporte = evaluar_candidata_oos(
        _leer_csv(args.train), _leer_csv(args.validacion), args.candidata
    )
    print(json.dumps(reporte, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
