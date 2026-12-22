# Falsa ruptura: disponibilidad causal, retrasos y contraste histórico — 2026-12-22

Estado: investigación descriptiva, no confirmatoria. No modifica las estrategias, no autoriza operaciones ni aprendizaje. Se mantiene la evaluación sellada.

## Reproducción

Se verificaron los manifiestos y segmentos completos y se regeneró GEO_FALSA_RUPTURA_2 a partir de las 24 M1 previas. Coincidencia exacta de todas las señales normalizadas y etiquetas de los cuatro presupuestos anteriores (0, 5, 20 y 100 ms) con cada informe base. Se excluyen todos los candidatos simultáneos por sesión antes de separar el régimen y exigir contexto idéntico ya disponible antes de recibir la observación de entrada. Los presupuestos adicionales son simulaciones desde normalización y usan la primera observación posterior válida según el protocolo existente; no son medidas de latencia real, ni resultados de liquidación. Las etiquetas no verificadas permanecen en el denominador.

- previous: `pilot_f15d0cc15b414e229917e3169e9c69d6`, manifiesto `f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c`, informe local SHA256 `dead9c8830c9b3531759b2fbf94f3d4c6f6823c0f1eafb88afa006cfc42a225e`, señales 65, candidatas únicas 52, descartadas por colisión 13.
- recent: `pilot_cc024bbb62914649bc163477aea1eb34`, manifiesto `3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4`, informe local SHA256 `010cba9472fd2445ca82bfc83585de776ac85d992847a20833e95f3a56201aff`, señales 49, candidatas únicas 35, descartadas por colisión 14.
- latest: `pilot_b5b7ea38c65e4a5991f9e08be687f7f0`, manifiesto `80b7100a9ed9a76e20c1e2c9094f0c801079580a3a0f7a505782a92c64d70a2a`, informe local SHA256 `be2a92fa21c1c107a40c617e9c3858b48304a8bbd3d764a58046da7874d46ed1`, señales 47, candidatas únicas 39, descartadas por colisión 8.

## MIXTO, contexto idéntico antes de recepción

| Retardo adicional | S1 | S2 | S3 | Total |
|---:|---:|---:|---:|---:|
| 0 ms | 16/26 | 9/12 | 11/15 | 36/53 (67.92%) |
| 5 ms | 16/26 | 9/12 | 11/15 | 36/53 (67.92%) |
| 20 ms | 16/26 | 9/12 | 11/15 | 36/53 (67.92%) |
| 100 ms | 16/26 | 9/12 | 11/15 | 36/53 (67.92%) |
| 250 ms | 16/26 | 9/12 | 11/15 | 36/53 (67.92%) |
| 500 ms | 16/26 | 9/12 | 11/15 | 36/53 (67.92%) |
| 1000 ms | 15/26 | 7/12 | 11/15 | 33/53 (62.26%) |
| 2000 ms | 16/26 | 8/12 | 12/15 | 36/53 (67.92%) |
| 5000 ms | 15/26 | 7/12 | 12/15 | 34/53 (64.15%) |

A 100 ms: 36/53 (67.92%), +10 unidades hipotéticas con payout 0.75; S1 16/26, S2 9/12, S3 11/15. Se excluyeron dos de las 55 señales MIXTO originales por contexto incompleto en recepción (una coincidencia). Solo un bloque completo separado por sesión: 12/20 en S1; los demás son parciales. No se alcanza la cobertura mínima de la auditoría anterior (53/3167 = 1.67%). A 1000 ms dos sesiones caen por debajo de 60%; a 5000 ms también dos. No hay razón para seleccionar un retardo por su mejor etiqueta retrospectiva.

El desplazamiento mediano del evento de referencia desde el inicio de la vela target a presupuesto 100 ms fue 746, 783 y 537 ms respectivamente para MIXTO. Esto no es latencia de ejecución del broker.

## Contexto geométrico

| Régimen y magnitud mediana | S1 | S2 | S3 |
|---|---:|---:|---:|
| MIXTO sweep | 0.367 | 0.269 | 0.268 |
| MIXTO room | 5.897 | 5.573 | 5.679 |
| MIXTO distance | 0.600 | 0.474 | 0.588 |
| MIXTO recovery | 0.538 | 0.518 | 0.585 |
| RANGO sweep | 0.227 | 0.490 | 0.396 |
| RANGO room | 3.328 | 3.796 | 3.739 |
| RANGO distance | 0.678 | 0.542 | 0.502 |
| RANGO recovery | 0.630 | 0.615 | 0.600 |

Magnitudes en unidades de la mediana del rango de las 22 velas anteriores al barrido y confirmación. El espacio hasta el nivel contrario (room) es descriptivamente mayor en MIXTO en las tres sesiones. No se fijó un umbral nuevo ni se evaluó correlación como prueba independiente.

## Contraste M1 histórico

Cuatro archivos con hashes del plan de portabilidad previo, 77 fuentes CSV. Se quitaron intervalos solapados por activo conforme al procedimiento existente, se exigieron 24 velas cerradas contiguas y se excluyeron todos los minutos simultáneos antes de separar RANGO/MIXTO. Se compara apertura con cierre, no precio de recepción ni de ejecución. Los archivos son desarrollo consumido, no validación independiente. 242403 ventanas RANGO/MIXTO totales y 10471 en los cinco activos de interés.

| Universo | Régimen | Aciertos/candidatos | PnL hipotético 0.75 | Bloques >=12/20 |
|---|---|---:|---:|---:|
| ALL | RANGO | 1096/2211 (49.57%) | -293.00 | 23/110 |
| ALL | MIXTO | 1124/2220 (50.63%) | -253.00 | 30/111 |
| EXISTING_FIVE | RANGO | 163/327 (49.85%) | -41.75 | 4/16 |
| EXISTING_FIVE | MIXTO | 127/278 (45.68%) | -55.75 | 3/13 |

MIXTO en los cinco activos: 42/109, 47/83 y 38/86 en los tres archivos con candidatos; el cuarto no aporta candidatos en ese universo. 127/278 (45.68%), -55.75 unidades hipotéticas. El contraste amplio es 1124/2220 (50.63%). No apoya una ventaja generalizable. Los bloques históricos totales son descriptivos y pueden cruzar límites de archivo, a diferencia de las tres sesiones intravela.

## Conclusión y siguiente paso

El hallazgo intravela permanece al exigir contexto previo, pero la portabilidad histórica OHLC es negativa. Diferencias de épocas, activos y definiciones de entrada impiden atribuir la brecha a una causa. No promover ni modificar thresholds; comparar las etiquetas apertura/cierre y recepción/cierre en las MISMAS ventanas intravela para separar efecto de precio de entrada de cambios temporales.

16/16 pruebas locales: seis nuevas de recepción, tres nuevas de M1 y siete de regresión de estabilidad. No se abre ninguna operación.
