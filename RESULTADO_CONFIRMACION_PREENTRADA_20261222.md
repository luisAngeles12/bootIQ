# Confirmación preentrada de falsa ruptura — 2026-12-22

Estado: desarrollo descriptivo, sin selección de filtros, no confirmatorio, sin órdenes ni aprendizaje.

## Método

Se cruzaron los informes de geometría, presión y recepción obtenidos de los segmentos previamente verificados. Se exigió digest SHA256 exacto del informe de geometría utilizado para calcular presión, igualdad de sesión/manifiesto, universo completo de la unión de mecanismos, secuencia de entrada, régimen y etiqueta +100 ms. Las dos refinaciones originales son subconjuntos del padre; se exige igualdad de etiquetas y secuencia. En falsa ruptura se elimina toda colisión por minuto ANTES del régimen y contexto idéntico en recepción. Se conservan 53 MIXTO y 67 RANGO. Se presentan TODOS los estados de los indicadores existentes (5, 15, 30 s de movimiento y balance de cotizaciones y gap inicial), no se elige el mejor. La presión es un proxy de movimientos de precio, no volumen ni flujo real de órdenes. El gap usa la primera observación disponible al normalizar.

En la unión general se aplica veto de colisión antes de separar mecanismos; los grupos se pueden solapar. No hay afirmación de contexto estricto en recepción de los candidatos de esa unión. El movimiento y balance se calculan con cotizaciones cerradas estrictamente previas a recibir la entrada.

## Falsa ruptura: resultados por estrato

| Régimen | Métrica | Estado | S1 | S2 | S3 | Total |
|---|---|---|---:|---:|---:|---:|
| MIXTO | GEO_FALSA_RUPTURA_TESTADA | True | 2/2 | 0/1 | 1/2 | 3/5 (60.00%) |
| MIXTO | GEO_FALSA_RUPTURA_TESTADA | False | 14/24 | 9/11 | 10/13 | 33/48 (68.75%) |
| MIXTO | GEO_FALSA_RUPTURA_CONFIRMACION | True | 8/14 | 3/4 | 6/7 | 17/25 (68.00%) |
| MIXTO | GEO_FALSA_RUPTURA_CONFIRMACION | False | 8/12 | 6/8 | 5/8 | 19/28 (67.86%) |
| MIXTO | 5_movement | ALIGNED | 11/18 | 5/7 | 6/10 | 22/35 (62.86%) |
| MIXTO | 5_movement | OPPOSED | 5/7 | 4/5 | 3/3 | 12/15 (80.00%) |
| MIXTO | 5_movement | FLAT | 0/1 | 0/0 | 2/2 | 2/3 (66.67%) |
| MIXTO | 5_movement | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| MIXTO | 5_pressure | ALIGNED | 7/14 | 5/6 | 7/9 | 19/29 (65.52%) |
| MIXTO | 5_pressure | OPPOSED | 6/8 | 3/5 | 3/3 | 12/16 (75.00%) |
| MIXTO | 5_pressure | FLAT | 3/4 | 1/1 | 1/3 | 5/8 (62.50%) |
| MIXTO | 5_pressure | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| MIXTO | 15_movement | ALIGNED | 12/20 | 3/5 | 8/12 | 23/37 (62.16%) |
| MIXTO | 15_movement | OPPOSED | 3/5 | 6/7 | 3/3 | 12/15 (80.00%) |
| MIXTO | 15_movement | FLAT | 1/1 | 0/0 | 0/0 | 1/1 (100.00%) |
| MIXTO | 15_movement | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| MIXTO | 15_pressure | ALIGNED | 11/16 | 4/5 | 6/8 | 21/29 (72.41%) |
| MIXTO | 15_pressure | OPPOSED | 4/8 | 4/5 | 4/5 | 12/18 (66.67%) |
| MIXTO | 15_pressure | FLAT | 1/2 | 1/2 | 1/2 | 3/6 (50.00%) |
| MIXTO | 15_pressure | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| MIXTO | 30_movement | ALIGNED | 12/21 | 6/9 | 10/13 | 28/43 (65.12%) |
| MIXTO | 30_movement | OPPOSED | 4/4 | 3/3 | 1/2 | 8/9 (88.89%) |
| MIXTO | 30_movement | FLAT | 0/1 | 0/0 | 0/0 | 0/1 (0.00%) |
| MIXTO | 30_movement | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| MIXTO | 30_pressure | ALIGNED | 11/19 | 5/6 | 10/12 | 26/37 (70.27%) |
| MIXTO | 30_pressure | OPPOSED | 4/6 | 3/4 | 1/3 | 8/13 (61.54%) |
| MIXTO | 30_pressure | FLAT | 1/1 | 1/2 | 0/0 | 2/3 (66.67%) |
| MIXTO | 30_pressure | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| MIXTO | opening_quote_gap | ALIGNED | 7/10 | 4/5 | 4/5 | 15/20 (75.00%) |
| MIXTO | opening_quote_gap | OPPOSED | 7/13 | 5/7 | 6/8 | 18/28 (64.29%) |
| MIXTO | opening_quote_gap | FLAT | 2/3 | 0/0 | 1/2 | 3/5 (60.00%) |
| MIXTO | opening_quote_gap | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| RANGO | GEO_FALSA_RUPTURA_TESTADA | True | 2/5 | 4/8 | 6/8 | 12/21 (57.14%) |
| RANGO | GEO_FALSA_RUPTURA_TESTADA | False | 8/17 | 7/15 | 9/14 | 24/46 (52.17%) |
| RANGO | GEO_FALSA_RUPTURA_CONFIRMACION | True | 1/6 | 2/6 | 5/8 | 8/20 (40.00%) |
| RANGO | GEO_FALSA_RUPTURA_CONFIRMACION | False | 9/16 | 9/17 | 10/14 | 28/47 (59.57%) |
| RANGO | 5_movement | ALIGNED | 8/16 | 8/18 | 10/16 | 26/50 (52.00%) |
| RANGO | 5_movement | OPPOSED | 2/6 | 3/4 | 5/6 | 10/16 (62.50%) |
| RANGO | 5_movement | FLAT | 0/0 | 0/1 | 0/0 | 0/1 (0.00%) |
| RANGO | 5_movement | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| RANGO | 5_pressure | ALIGNED | 8/13 | 5/14 | 8/14 | 21/41 (51.22%) |
| RANGO | 5_pressure | OPPOSED | 1/7 | 4/6 | 3/4 | 8/17 (47.06%) |
| RANGO | 5_pressure | FLAT | 1/2 | 2/3 | 4/4 | 7/9 (77.78%) |
| RANGO | 5_pressure | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| RANGO | 15_movement | ALIGNED | 7/16 | 8/18 | 11/17 | 26/51 (50.98%) |
| RANGO | 15_movement | OPPOSED | 2/5 | 2/4 | 4/5 | 8/14 (57.14%) |
| RANGO | 15_movement | FLAT | 1/1 | 1/1 | 0/0 | 2/2 (100.00%) |
| RANGO | 15_movement | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| RANGO | 15_pressure | ALIGNED | 7/12 | 6/17 | 12/18 | 25/47 (53.19%) |
| RANGO | 15_pressure | OPPOSED | 1/5 | 3/4 | 1/1 | 5/10 (50.00%) |
| RANGO | 15_pressure | FLAT | 2/5 | 2/2 | 2/3 | 6/10 (60.00%) |
| RANGO | 15_pressure | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| RANGO | 30_movement | ALIGNED | 6/17 | 10/20 | 14/19 | 30/56 (53.57%) |
| RANGO | 30_movement | OPPOSED | 4/5 | 1/3 | 1/3 | 6/11 (54.55%) |
| RANGO | 30_movement | FLAT | 0/0 | 0/0 | 0/0 | 0/0 |
| RANGO | 30_movement | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| RANGO | 30_pressure | ALIGNED | 6/14 | 10/18 | 13/18 | 29/50 (58.00%) |
| RANGO | 30_pressure | OPPOSED | 3/5 | 1/3 | 2/4 | 6/12 (50.00%) |
| RANGO | 30_pressure | FLAT | 1/3 | 0/2 | 0/0 | 1/5 (20.00%) |
| RANGO | 30_pressure | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |
| RANGO | opening_quote_gap | ALIGNED | 4/8 | 4/9 | 4/7 | 12/24 (50.00%) |
| RANGO | opening_quote_gap | OPPOSED | 4/12 | 7/14 | 9/12 | 20/38 (52.63%) |
| RANGO | opening_quote_gap | FLAT | 2/2 | 0/0 | 2/3 | 4/5 (80.00%) |
| RANGO | opening_quote_gap | UNAVAILABLE | 0/0 | 0/0 | 0/0 | 0/0 |

## Comparadores de movimiento contrario en unión general (sin exigir contexto estricto por candidato)

| Mecanismo | Ventana | S1 | S2 | S3 | Total |
|---|---|---:|---:|---:|---:|
| ALL | 5_movement | 9/20 | 13/21 | 12/23 | 34/64 |
| ALL | 15_movement | 9/18 | 11/18 | 8/18 | 28/54 |
| ALL | 30_movement | 5/6 | 5/10 | 5/13 | 15/29 |
| REVERSAL | 5_movement | 6/14 | 7/11 | 9/15 | 22/40 |
| REVERSAL | 15_movement | 5/11 | 8/11 | 6/13 | 19/35 |
| REVERSAL | 30_movement | 5/5 | 5/8 | 3/11 | 13/24 |
| COMPRESSION | 5_movement | 3/6 | 6/9 | 3/7 | 12/22 |
| COMPRESSION | 15_movement | 4/7 | 4/7 | 2/5 | 10/19 |
| COMPRESSION | 30_movement | 0/1 | 0/2 | 2/2 | 2/5 |
| PULLBACK | 5_movement | 1/1 | 0/1 | 0/1 | 1/3 |
| PULLBACK | 15_movement | 1/1 | 0/1 | 0/0 | 1/2 |
| PULLBACK | 30_movement | 0/0 | 0/0 | 0/0 | 0/0 |

## Hallazgo y límites

- MIXTO movimiento contrario 5 s: 12/15 (80%), 5/7, 4/5, 3/3. Solo 0.47% de 3167 ventanas, ningún bloque de 20, límite Wilson unilateral descriptivo 59.12% bajo supuesto binomial no garantizado. Es una partición retrospectiva entre múltiples estados, no prueba de ventaja. El 15 s contrario también da 12/15, sobre otro conjunto; no seleccionar uno por etiqueta.
- MIXTO movimiento contrario 30 s: 8/9 (88.89%), 4/4, 3/3, 1/2. No supera el objetivo por sesión en la última captura. El mecanismo contrario ya existía; no es nueva evidencia independiente.
- Confirmación estructural original en MIXTO: 17/25 (68%) frente a 19/28 (67.86%) no retenidos. No mejora la precisión de manera útil; nivel testado solo 3/5.
- La unión amplia no replica el 5 s contrario: 34/64 (53.13%); reversión 22/40 (55%). RANGO falsa ruptura 10/16 (62.5%) pero 2/6 en S1. No generalizar.
- En conjunto, ninguna nueva confirmación alcanza las condiciones de cobertura y tamaño. No se ajustan ni promueven reglas. El inventario sigue sin certificar. No se autoriza PRACTICE operativa.

SHA256 del informe agregado completo: `f555daee3daf6263b5b36a9f42bb45ec8122ddfaccc01cad6ac490af8ecc080e`.

50/50 pruebas focalizadas locales: 8 nuevas y 42 regresiones. No son operaciones.
