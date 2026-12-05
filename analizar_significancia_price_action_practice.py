"""Contraste exploratorio exacto de categorias Price Action en cierres PRACTICE.

Utiliza un informe oficial COMPLETO y compara cada accion_precio con su
complemento (Fisher unilateral por cola de perdidas). Corrige TODOS los
contrastes mediante Holm para evitar destacar selectivamente la mejor
categoria. No es validacion OOS ni simulacion de mejora al operar.
Solo lectura: no modifica estrategias, memoria ni autorizaciones.
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

from comparar_patron_bloques_practice import _validar_bloque, _metricas


def _cola_hipergeometrica(wins_categoria, n_categoria, wins_total, n_total):
    """P(X <= observados): categorias con menos aciertos que el resto."""
    if not (0 <= wins_categoria <= n_categoria <= n_total
            and 0 <= wins_total <= n_total):
        raise ValueError("CONTINGENCIA_INVALIDA")
    perdidas_total = n_total - wins_total
    denominador = math.comb(n_total, n_categoria)
    minimo = max(0, n_categoria - perdidas_total)
    maximo = min(wins_categoria, n_categoria, wins_total)
    return sum(
        math.comb(wins_total, k) * math.comb(perdidas_total, n_categoria - k)
        for k in range(minimo, maximo + 1)
    ) / denominador


def analizar_informe(informe):
    operaciones = _validar_bloque(informe, set())
    categorias = defaultdict(list)
    for op in operaciones:
        categoria = op["accion_precio"]
        if categoria in {"", "SIN_DATO", "SIN_DATOS"}:
            categoria = "SIN_DATO"
        categorias[categoria].append(op)
    n = len(operaciones)
    wins = sum(op["pnl"] > 0 for op in operaciones)
    resultados = []
    for nombre, grupo in sorted(categorias.items()):
        w = sum(op["pnl"] > 0 for op in grupo)
        resultados.append({
            "categoria": nombre,
            "metricas": _metricas(grupo),
            "p_fisher_unilateral_menos_aciertos": round(
                _cola_hipergeometrica(w, len(grupo), wins, n), 8
            ),
        })
    # Holm step-down: orden ascendente por p; ajuste monotono, con
    # numero total de categorias probadas, incluidas las favorables.
    ordenados = sorted(resultados, key=lambda x: (
        x["p_fisher_unilateral_menos_aciertos"], x["categoria"]
    ))
    acumulado = 0.0
    for i, fila in enumerate(ordenados):
        acumulado = min(1.0, max(
            acumulado,
            (len(ordenados) - i) * fila["p_fisher_unilateral_menos_aciertos"]
        ))
        fila["p_holm_ajustado"] = round(acumulado, 8)
        fila["destaca_tras_holm_005"] = acumulado < .05
    return {
        "modo": "DIAGNOSTICO_EXPLORATORIO_CATEGORIAS_PRACTICE",
        "baseline": _metricas(operaciones),
        "numero_hipotesis_contrastadas": len(resultados),
        "categorias": ordenados,
        "resultado_exploratorio_no_confirma_ventaja": True,
        "limitaciones": [
            "Fisher asume asignaciones intercambiables; cierres relacionados temporalmente pueden vulnerarlo.",
            "Holm corrige comparaciones entre estas categorias, no todas las hipotesis examinadas en otras auditorias.",
            "La categoria se analiza retrospectivamente y requiere replicacion temporal externa.",
            "Resultados con autoridad bootstrap no atribuyen ventaja al Cerebro estadistico normal.",
            "Excluir un grupo no demuestra el rendimiento de las operaciones que el bot habria elegido en su lugar.",
        ],
        "modifica_selector": False,
        "autoriza_operaciones": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("informe", help="JSON oficial de 20 cierres PRACTICE")
    args = parser.parse_args()
    with Path(args.informe).open(encoding="utf-8-sig") as f:
        datos = json.load(f)
    print(json.dumps(analizar_informe(datos), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
