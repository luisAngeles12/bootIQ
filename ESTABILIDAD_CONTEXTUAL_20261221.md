# Estabilidad contextual entre fuentes de desarrollo (21-12-2026)

No se añaden filtros ni se cambian estrategias. Se analizan las 21
familias comunes de 24 barras de EXPERIMENTO_IMPULSO_RETROCESO_20261221.md.
Son tres CSV históricos (11000 barras, 10780 ventanas evaluadas) y dos
replays previamente verificados (2092 ventanas 24 M1). No se captura
nada nuevo. Los informes derivados son explícitos y se registran hashes;
no sustituyen la verificación de los archivos fuente.

## Método fijo

Separo universo total de replay (cinco activos) del común con histórico
(AUDUSD-OTC, EURUSD-OTC, USDINR-OTC). Desgloso por activo, régimen,
dirección y la intersección de las tres dimensiones. No selecciono
el mejor subgrupo. Para contraste estandarizado descriptivo, exijo
20 etiquetas binarias por fuente en el estrato y peso cada estrato
por el menor de ambos conteos binarios. Conservo estratos no admitidos,
planos, no verificados, resultados de ambas sesiones y exclusiones.
El criterio 20 es diagnóstico de soporte, no potencia estadística,
no evidencia independiente ni aprobación. La fuente y la época están
confundidas; etiqueta M1 apertura-cierre vs cotización observada
a presupuesto 100 ms. No agrego tasas entre dimensiones.

## Resultados (aciertos/binarios, no operaciones)

| Detector | Histórico | Replay todos | Replay 3 activos comunes | Replay otros 2 activos |
|---|---:|---:|---:|---:|
| BASE | 131/250 | 24/44 | 17/30 | 7/14 |
| GEO_BASE_UBICACION | 97/184 | 17/33 | 11/21 | 6/12 |
| GEO_FALSA_RUPTURA_2 | 290/599 | 60/114 | 38/68 | 22/46 |
| GEO_FALSA_RUPTURA_CONFIRMACION | 106/219 | 19/40 | 13/25 | 6/15 |
| GEO_FALSA_RUPTURA_TESTADA | 93/187 | 12/25 | 8/16 | 4/9 |
| GEO_PULLBACK_TENDENCIA | 0/0 | 0/0 | 0/0 | 0/0 |
| GEO_RECHAZO_APROXIMACION | 130/247 | 22/37 | 14/23 | 8/14 |
| GEO_RECHAZO_NIVEL | 170/310 | 25/44 | 17/28 | 8/16 |
| GEO_RECHAZO_TESTADO | 56/102 | 3/8 | 2/6 | 1/2 |
| IMP_REFERENCIA | 395/787 | 74/140 | 50/97 | 24/43 |
| IMP_RETROCESO_CONFIRMADO | 10/21 | 2/5 | 1/1 | 1/4 |
| IMP_RETROCESO_PROFUNDO | 2/2 | 0/0 | 0/0 | 0/0 |
| IMP_RETROCESO_SOMERO | 8/19 | 2/5 | 1/1 | 1/4 |
| MOV_AGOTAMIENTO | 86/165 | 18/39 | 6/19 | 12/20 |
| MOV_AGOTAMIENTO_ZONA | 43/90 | 11/25 | 3/11 | 8/14 |
| MOV_COMPRESION_ALINEADA | 94/206 | 29/48 | 17/27 | 12/21 |
| MOV_COMPRESION_RUPTURA | 212/449 | 54/103 | 33/57 | 21/46 |
| VOL_COMPRESION_ESPACIO | 15/33 | 2/5 | 1/3 | 1/2 |
| VOL_COMPRESION_EXTREMO | 55/104 | 19/31 | 12/17 | 7/14 |
| VOL_RECHAZO_CONTRACCION | 92/168 | 10/19 | 8/12 | 2/7 |
| VOL_RECHAZO_EXPANSION | 78/142 | 15/25 | 9/16 | 6/9 |

## Contrastes con soporte mínimo por dimensión

| Detector | Dimensión | Estratos | Peso común | Histórico estandarizado | Replay estandarizado |
|---|---|---:|---:|---:|---:|
| BASE | regime | 1 | 30 | 52.40% | 56.67% |
| GEO_BASE_UBICACION | regime | 1 | 21 | 52.72% | 52.38% |
| GEO_FALSA_RUPTURA_2 | asset | 2 | 52 | 49.73% | 57.69% |
| GEO_FALSA_RUPTURA_2 | regime | 2 | 68 | 48.37% | 55.88% |
| GEO_FALSA_RUPTURA_2 | direction | 2 | 68 | 48.04% | 55.88% |
| IMP_REFERENCIA | asset | 2 | 78 | 49.83% | 51.28% |
| IMP_REFERENCIA | regime | 1 | 66 | 48.85% | 53.03% |
| IMP_REFERENCIA | direction | 2 | 97 | 50.09% | 51.55% |
| MOV_COMPRESION_RUPTURA | asset | 2 | 41 | 42.95% | 68.29% |
| MOV_COMPRESION_RUPTURA | regime | 1 | 38 | 45.25% | 47.37% |
| MOV_COMPRESION_RUPTURA | direction | 2 | 57 | 47.39% | 57.89% |

Solo 3 detectores tienen algún estrato con soporte por activo, 5 por
régimen y 3 por dirección. Ninguno por activo+régimen+dirección.
En ningún contraste estandarizado ambos porcentajes llegan a 60%.
Ejemplo: compresión ruptura en activo común soportado produce 68.29%
en replay frente a 42.95% histórico. Igualar activo no soluciona
la diferencia; no se puede atribuir causalmente a época o fuente.

### Diagnóstico de las hipótesis más relevantes

| Familia / régimen (3 activos comunes) | Histórico | Replay |
|---|---:|---:|
| Rechazo nivel / mixto | 87/162 (53.70%) | 11/15 (73.33%) |
| Rechazo nivel / rango | 83/148 (56.08%) | 6/13 (46.15%) |
| Compresión alineada / mixto | 57/119 (47.90%) | 12/14 (85.71%) |
| Compresión alineada / rango | 30/75 (40.00%) | 5/12 (41.67%) |
| Compresión extremo / mixto | 35/72 (48.61%) | 9/10 (90.00%) |
| Rechazo expansión / mixto | 37/73 (50.68%) | 7/9 (77.78%) |

Ningún renglón alcanza 20 etiquetas binarias de replay. Los valores
elevados en régimen mixto no se reproducen en histórico. No activar
filtro mixto ni seleccionar USDINR por resultados de esta muestra.
La comparabilidad exige más cobertura causal independiente para
los estratos, no más refinamiento sobre los mismos resultados.
No confundir 60% direccional con rentabilidad.

## Reproducción

    python auditar_estabilidad_contextual.py --historical HIST1 HIST2 HIST3 --causal REPLAY1 REPLAY2

Hashes de informes derivados verificados para este análisis:

- imp-pilot_cc024bbb62914649bc163477aea1eb34.json: fffb8080bbac98feeeda7cae0759eb38e08db1216127892fbed15731dbaee063
- imp-pilot_f15d0cc15b414e229917e3169e9c69d6.json: 2c57540c942ed0f96a8913c8ef841adb9d36199486b6287650d3f62c9560db64
- imp-selected-data_backtest_1m_actual_20260918_raw-AUDUSD-OTC.json: 95daf65467c42831bb1458b8debe1da0b964500bdb654ad26fedb0b9f702a19a
- imp-selected-data_backtest_oos-EURUSD-OTC.json: b1aa8036db971c51338831b8ba2401757ed35e339ed38b009c138ce631712049
- imp-selected-data_backtest_oos3_d6_raw-USDINR-OTC.json: 5f3f4eb6191e3f0cc4435c5a15914dfae7a2b25f3010a68fbd62246138ed938c

206 pruebas focalizadas offline (6 nuevas) aprobadas con configuración
mínima simulada. No suite completa ni conexión broker. Evaluación,
aprendizaje y órdenes sellados.
