"""Verificacion independiente de la meta: 12/20 y PnL positivo PRACTICE.

Solo cierres ejecutados con modo PRACTICE EXPLICITO y timestamp posterior
al congelamiento del experimento. No selecciona estrategias, no predice,
no cambia umbrales, no envia ordenes ni promociona memoria oficial.
"""
import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from construir_memoria_ejecutadas_train_practice import _limpiar

CORTE_UTC = datetime(2026, 11, 22, tzinfo=timezone.utc)
TAMANO_BLOQUE = 20
MIN_BLOQUES = 3
MIN_DIAS = 3
VICTORIAS_MINIMAS = 12


def _utc(fecha):
    # Fechas ingenuas no son prueba de orden temporal UTC.
    if fecha.tzinfo is None or fecha.utcoffset() is None:
        return None
    return fecha.astimezone(timezone.utc)


def _wilson_inferior(wins, total):
    if not total:
        return None
    z = 1.96
    p = wins / total
    den = 1 + z*z/total
    return (p + z*z/(2*total) -
            z*math.sqrt(p*(1-p)/total + z*z/(4*total*total))) / den


def verificar(filas):
    validos, descartes = _limpiar(filas)
    prospectivos = []
    exclusion = Counter()
    auditoria_fechas = Counter()
    for fecha, oid, pnl, fila in validos:
        if fila["_procedencia_practice_auditoria"] != "CSV_MODO_PRACTICE":
            exclusion["LEGADO_SIN_MARCA_EXPLICITA"] += 1
            continue
        momento = _utc(fecha)
        if momento is None:
            exclusion["FECHA_SIN_ZONA_HORARIA"] += 1
            # Metadatos complementarios: solo se comprueba si hay fechas
            # UTC parseables. Ninguna reemplaza automaticamente la fecha
            # de la orden ni demuestra que la apertura fuera un fill IQ.
            for campo in ("fecha_apertura_registro_local_utc",
                          "fecha_conciliacion_local_utc"):
                valor = str(fila.get(campo) or "").strip()
                if not valor:
                    auditoria_fechas[campo + "_AUSENTE"] += 1
                    continue
                try:
                    dt = datetime.fromisoformat(valor.replace("Z", "+00:00"))
                    if _utc(dt) is not None:
                        auditoria_fechas[campo + "_UTC_VALIDO"] += 1
                    else:
                        auditoria_fechas[campo + "_SIN_ZONA"] += 1
                except (ValueError, TypeError, OverflowError):
                    auditoria_fechas[campo + "_INVALIDO"] += 1
            continue
        if momento < CORTE_UTC:
            exclusion["PREVIO_AL_CORTE"] += 1
            continue
        prospectivos.append((momento, oid, pnl))
    prospectivos.sort(key=lambda x: (x[0], x[1]))
    bloques = []
    for i in range(0, len(prospectivos) // TAMANO_BLOQUE * TAMANO_BLOQUE, TAMANO_BLOQUE):
        operaciones = prospectivos[i:i+TAMANO_BLOQUE]
        ganadas = sum(pnl > 0 for _, _, pnl in operaciones)
        neto = round(sum(pnl for _, _, pnl in operaciones), 2)
        minutos = len({t.replace(second=0, microsecond=0)
                       for t, _, _ in operaciones})
        bloques.append({
            "numero": len(bloques)+1,
            "inicio_utc": operaciones[0][0].isoformat(),
            "fin_utc": operaciones[-1][0].isoformat(),
            "total": TAMANO_BLOQUE,
            "ganadas": ganadas,
            "perdidas": TAMANO_BLOQUE - ganadas,
            "winrate_pct": round(100*ganadas/TAMANO_BLOQUE, 2),
            "pnl_neto": neto,
            "minutos_distintos": minutos,
            "cumple_bloque": ganadas >= VICTORIAS_MINIMAS
                and neto > 0 and minutos == TAMANO_BLOQUE,
        })
    dias = len({t.date() for t, _, _ in prospectivos})
    wins = sum(pnl > 0 for _, _, pnl in prospectivos)
    n = len(prospectivos)
    wilson = _wilson_inferior(wins, n)
    neto = round(sum(pnl for _, _, pnl in prospectivos), 2)
    bloques_suficientes = len(bloques) >= MIN_BLOQUES
    objetivo = (
        bloques_suficientes and dias >= MIN_DIAS
        and all(b["cumple_bloque"] for b in bloques)
        and neto > 0 and wilson is not None and wilson > 0.5
    )
    return {
        "tipo": "VALIDACION_META_60_CADA_20_PRACTICE",
        "corte_utc_inclusivo": CORTE_UTC.isoformat(),
        "meta_por_bloque": {"tamano": TAMANO_BLOQUE, "min_victorias": VICTORIAS_MINIMAS,
                           "pnl_positivo": True, "minutos_independientes": True},
        "minimo_bloques": MIN_BLOQUES,
        "minimo_dias": MIN_DIAS,
        "operaciones_prospectivas": n,
        "dias_prospectivos": dias,
        "bloques_completos": bloques,
        "operaciones_sin_bloque_completo": n % TAMANO_BLOQUE,
        "winrate_global_pct": round(100*wins/n, 2) if n else None,
        "limite_inferior_wilson_95_pct": round(100*wilson, 2) if wilson is not None else None,
        "pnl_neto_total": neto,
        "descartes_historial": descartes,
        "exclusiones_validacion": dict(sorted(exclusion.items())),
        "diagnostico_fechas_complementarias_no_autorizantes": dict(sorted(auditoria_fechas.items())),
        "evidencia_objetivo_60_por_bloques": objetivo,
        "estado": ("EVIDENCIA_HISTORICA_PROSPECTIVA_SUFICIENTE"
                   if objetivo else "NO_DEMOSTRADO"),
        "autoriza_operaciones": False,
        "modifica_memoria": False,
        "advertencia": (
            "Los bloques verifican una propiedad observada, no garantizan "
            "el siguiente bloque. No prueban causalidad ni permiten operar REAL. "
            "La fecha del CSV no acredita por si sola la recoleccion en vivo."
        ),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivo", nargs="?", default="historial_bot.csv")
    args = ap.parse_args()
    with Path(args.archivo).open(encoding="utf-8-sig", newline="") as archivo:
        filas = csv.DictReader(archivo)
        try:
            reporte = verificar(filas)
        except ValueError as exc:
            if str(exc) != "ZONAS_HORARIAS_NO_ORDENABLES":
                raise
            print(json.dumps({
                "tipo": "VALIDACION_META_60_CADA_20_PRACTICE",
                "estado": "EVIDENCIA_NO_EVALUABLE",
                "error": str(exc),
                "evidencia_objetivo_60_por_bloques": False,
                "autoriza_operaciones": False,
                "advertencia": (
                    "Las fechas locales y UTC del historial no se pueden "
                    "ordenar con seguridad; no se combinaron para evitar "
                    "alterar el orden cronologico."
                ),
            }, ensure_ascii=False, indent=2))
            return 2
    print(json.dumps(reporte, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
