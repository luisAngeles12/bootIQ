# Aproximación a niveles previos V1 — 21-12-2026

Diagnóstico de desarrollo, sin autorización de operaciones ni aprendizaje.
Hipótesis nuevas y separadas de REVERSAL_OPPOSED_30S_V1: 18 barras cerradas
fijan los extremos y rango mediano, seis barras posteriores se acercan
a un mismo extremo desde dentro. Distancia inicial >= un rango mediano,
terminal <= medio rango; ambas mitades de tres minutos deben progresar.
Aceleración compara último desplazamiento con primero y espera continuación;
desaceleración espera reversión. Empates numéricos (1e-9 del rango) se
abstienen, también ambigüedad o contexto inválido. No se mueve el nivel
con las seis barras de aproximación. No se lee vela objetivo al decidir.
Los parámetros son diseño exploratorio; no se ajustaron a etiquetas.
Se detectó redondeo binario en empates durante implementación y se
repitió el cribado/replay con tolerancia fija antes del informe.

## Histórico M1

Mismos cuatro ZIP y hashes de PORTABILIDAD_CONFLUENCIA_M1_20261221.md.
250604 ventanas evaluadas tras excluir solapamientos. No es holdout.
Resultados sin colisión de minuto, planos no son aciertos:

| Hipótesis | Aciertos/candidatos | % | Bloques >=12/completos |
|---|---:|---:|---:|
| Aceleración continuación | 1413/2902 | 48.69% | 34/145 |
| Desaceleración reversión | 1317/2562 | 51.41% | 43/128 |

Tres activos comunes: aceleración 66/150 (44%), desaceleración 82/152
(53.95%). Aciertos/binarios antes de colisiones, todos los activos:
2017/4030 y 1707/3368 respectivamente. Sin evidencia de ventaja
M1 sostenida; no seleccionar por activos o ajustar umbrales.

## Replay causal de dos capturas completas ya consumidas

Manifest SHA f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c
y 3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4.
Se verificaron ambas de nuevo (233416 + 233533 registros). Se exige
contexto de 24 barras reconstruible estrictamente antes del recibo
de la primera observación de objetivo; referencia de etiqueta a 100 ms
después de normalización, no fill del broker. Se conservan planos.
2060 ventanas evaluadas (1021 anterior, 1039 reciente).
Se evalúan separadas y, descriptivamente, concatenan solo sus señales
cronológicas (no contexto), excluyendo colisiones de minuto.

| Hipótesis | Anterior | Reciente | Total conservador | Cobertura |
|---|---:|---:|---:|---:|
| Aceleración continuación | 10/17 | 9/11 | 19/28 (67.86%) | 1.359% |
| Desaceleración reversión | 5/13 | 5/12 | 10/25 (40.0%) | 1.214% |

Aceleración: 19 coincidencias, 8 discrepancias, 1 plano; 70.37%
sobre 27 binarias, Wilson bilateral descriptivo 51.52%–84.15%.
Primer bloque completo 12 aciertos, 7 discrepancias y 1 plano;
parcial 7 aciertos/8. Cero bloques completos por sesión; una sola
repetición completa al juntar cronológicamente. La sesión anterior
no llega a 60%; cobertura muy inferior a 5%. Desaceleración: 2
candidatos excluidos por colisión; bloque 8/20, parcial 2/5.
Aceleración es una observación favorable en replay consumido, pero
contradice el histórico M1 (fuentes/épocas/etiquetas distintas);
no congelarla como candidata aprobada ni sumarla a la reversión
previa. No hay validación independiente ni rentabilidad comprobada.

## Implementación

auditar_aproximacion_nivel_v1.py:
--plan PLAN_JSON para cribado, --capture PILOT --sha MANIFEST_SHA
para replay. No se cambia producción, detectores operativos, ni
fingerprint de candidata previa. Seis pruebas unitarias nuevas
pasaron; 21 regresiones de cribado/confluencia pasaron (27 total).
No suite completa ni conexión al broker. Siguiente paso requiere
datos no utilizados durante descubrimiento; repetir selección en
estas fuentes no establece estabilidad.
