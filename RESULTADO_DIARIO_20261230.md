# Resultado: estrategias de 4 horas a 1 día — 2026-12-30

**Ninguna estrategia queda aprobada.** Cinco de 25 superaron TRAIN y VALIDACIÓN, pero su promedio perdió dinero en FINAL (Sharpe −0.46; −2.6% anual). Ninguna llegó al 60% de aciertos en ningún periodo. No se habilitan órdenes ni se modifica ningún componente operativo.

El protocolo (`PROTOCOLO_DIARIO_20261230.md`, commit `d4525179`) se fijó antes de calcular retornos. El simulador y la selección se fijaron en `d8ec1e22`, antes de abrir FINAL.

## Datos
- 930 pares USDT-M de Binance listados en algún momento, enero de 2020 a noviembre de 2026, con velas de 4 h y financiación. Descarga completa, sin errores ni velas duplicadas.
- Hasta 2024 entraron en el universo 161 pares, 9 de ellos ya retirados (LUNA incluida). En FINAL entraron 148.

## TRAIN (2020-07 a 2022-12) y VALIDACIÓN (2023-2024)
Resultados netos de 10 pb por lado y de la financiación real. Una operación es un tramo con el mismo signo en un par.

| Estrategia | Sharpe TRAIN | Sharpe VALID. | t junto | Días con ganancia % (TRAIN / VALID.) | Operaciones | Operaciones ganadoras % | Pasa |
|---|---|---|---|---|---|---|---|
| tendencia_7d | +0.73 | +0.34 | +1.3 | 51.8 / 46.6 | 9,254 | 35.0 | no |
| tendencia_30d | +1.08 | +0.66 | +2.0 | 55.3 / 49.2 | 4,422 | 38.2 | no |
| tendencia_90d | +0.07 | +0.24 | +0.3 | 51.9 / 49.9 | 2,754 | 34.9 | no |
| donchian_20_10 | +0.58 | +0.14 | +0.9 | 54.3 / 47.9 | 1,748 | 40.6 | no |
| donchian_55_20 | +0.63 | +0.15 | +0.9 | 53.9 / 47.7 | 977 | 41.1 | no |
| medias_10_50 | +0.93 | +0.15 | +1.3 | 54.4 / 49.1 | 1,827 | 42.5 | no |
| medias_20_100 | +0.44 | +0.32 | +0.8 | 53.9 / 50.1 | 1,228 | 44.5 | no |
| tendencia_7d_larga | +1.01 | +1.10 | +2.0 | 52.7 / 46.4 | 4,630 | 33.9 | sí |
| tendencia_30d_larga | +1.13 | +1.24 | +2.4 | 53.9 / 50.2 | 2,248 | 39.4 | sí |
| tendencia_90d_larga | +0.51 | +0.92 | +1.5 | 53.1 / 51.3 | 1,418 | 33.9 | no |
| donchian_20_10_larga | +0.96 | +0.76 | +1.8 | 51.2 / 49.1 | 936 | 41.5 | no |
| donchian_55_20_larga | +0.81 | +0.76 | +1.8 | 48.0 / 48.4 | 605 | 41.7 | no |
| medias_10_50_larga | +1.00 | +0.95 | +2.1 | 51.8 / 49.8 | 953 | 42.2 | sí |
| medias_20_100_larga | +0.72 | +0.98 | +1.9 | 51.9 / 51.3 | 661 | 41.8 | no |
| momento_rel_7d | +2.24 | -1.02 | +1.6 | 53.3 / 46.5 | 6,056 | 45.5 | no |
| momento_rel_30d | +0.60 | -0.33 | +0.4 | 52.8 / 51.8 | 3,145 | 45.1 | no |
| reversion_rel_1d | -2.83 | -2.34 | -5.6 | 42.7 / 46.2 | 15,044 | 52.1 | no |
| reversion_rel_3d | -2.98 | -1.19 | -4.4 | 42.6 / 49.9 | 9,038 | 53.6 | no |
| financiacion_7d | +1.49 | +1.85 | +3.1 | 53.9 / 54.3 | 2,839 | 50.4 | sí |
| 4h_tendencia_42 | +0.50 | +0.33 | +1.0 | 48.6 / 45.4 | 21,621 | 31.5 | no |
| 4h_tendencia_180 | +0.96 | +0.35 | +1.6 | 52.3 / 47.2 | 9,926 | 32.1 | no |
| 4h_donchian_120_60 | +0.62 | +0.39 | +1.2 | 53.2 / 48.6 | 2,070 | 41.0 | no |
| 4h_tendencia_42_larga | +0.77 | +1.05 | +1.7 | 51.1 / 46.6 | 10,779 | 31.9 | no |
| 4h_tendencia_180_larga | +0.99 | +1.01 | +2.0 | 52.3 / 48.8 | 4,982 | 33.9 | sí |
| 4h_donchian_120_60_larga | +0.83 | +0.93 | +1.8 | 50.3 / 49.5 | 1,099 | 42.0 | no |

`tendencia_30d` queda fuera por muy poco: su t es 1.994, que la tabla redondea a 2.0. La regla se aplicó sin redondear.

Referencias (Sharpe TRAIN / VALIDACIÓN): mantener BTC +0.44 / +1.81; universo a partes iguales +0.49 / +0.84.

## FINAL (2025-01 a 2026-11), abierto una vez
| Cartera | Sharpe | t | Retorno anual % | Peor caída % | Días con ganancia % |
|---|---|---|---|---|---|
| tendencia_7d_larga | -0.72 | -1.0 | -5.5 | -13.5 | 44.9 |
| tendencia_30d_larga | -0.52 | -0.7 | -3.9 | -14.8 | 50.9 |
| medias_10_50_larga | -0.08 | -0.1 | -0.6 | -11.1 | 51.5 |
| financiacion_7d | +0.33 | +0.5 | +0.7 | -2.3 | 51.1 |
| 4h_tendencia_180_larga | -0.48 | -0.6 | -3.7 | -14.3 | 49.1 |
| **Promedio (lo juzgado)** | **-0.46** | **-0.6** | **-2.6** | **-9.9** | **49.8** |
| Mantener BTC | -0.43 | -0.6 | -18.5 | -54.6 | 48.8 |
| Universo a partes iguales | -0.61 | -1.0 | -45.3 | -81.4 | 50.1 |

Fueron 6,796 operaciones, con 34.9% ganadoras. La regla exigía Sharpe ≥ 0.5 y t ≥ 1.645: **no confirmado**.

## Lectura
- Cuatro de las cinco que pasaron solo compran. Ganaron en los periodos en que el mercado subió y perdieron cuando bajó, lo que es compatible con exposición al mercado más que con una ventaja propia.
- `financiacion_7d` es la única positiva en los tres periodos (Sharpe +1.49, +1.85 y +0.33), pero en FINAL no se distingue de cero. Señalarla ahora es una elección hecha después de ver FINAL: solo podría juzgarse con datos posteriores a noviembre de 2026.
- El porcentaje de acierto no mide la rentabilidad. Las estrategias con más operaciones ganadoras (`reversion_rel_3d`, 53.6%, y `reversion_rel_1d`, 52.1%) son las que más consistentemente perdieron.
- Un t de −0.6 no demuestra que las estrategias pierdan siempre; indica que no hay evidencia de que ganen.

## Comprobaciones hechas después de abrir FINAL
No cambian el veredicto, que es el de la primera ejecución.
- Coste: el promedio sigue siendo negativo con 5 pb por lado (Sharpe −0.34) y sin costes (−0.22).
- Cambios de denominación: hay saltos de precio que parecen divisiones de contrato y no pérdidas (CRWD, KORU y SNDK en 2026; BNX en 2023). El simulador no los corrige. Ajustando los saltos de más de 40% entre velas, y SNDK a mano suponiendo 8 a 1, el promedio de FINAL queda en −0.47. No se comprobó con los anuncios de Binance.
- Por año: Sharpe −0.60 en 2025 y −0.29 en 2026.

## Límites
- El coste es un supuesto fijo; no se modela el impacto por tamaño ni el libro de órdenes.
- Desde 2025 el universo incluye contratos sobre acciones, distintos de los pares de los periodos anteriores.
- Son futuros de Binance, no opciones de IQ Option. El resultado no se traslada directamente a esa plataforma.
- Noviembre de 2025 a agosto de 2026 se había usado antes para señales intradía. FINAL ya no sirve como prueba independiente de ideas nuevas.

## Pruebas
`tests/test_estrategias_diarias.py`: 5 de 5. Cubren la ausencia de información futura en las 25 señales, el inicio de la posición, el coste, el signo de la financiación, el retiro de pares, y un control con ruido y otro con tendencia real. Suite completa: 2,554 pasan, 4 omitidas, 7 fallos en `test_registro_incremental_experimental_v2` y 1 error de recolección en `test_estrategia_geometria_contextual_v2`; ya existían antes de este trabajo.

## Reproducir
Con `BOOTIQ_TRABAJO` apuntando a la carpeta de trabajo:
```
python investigacion_replay_20261230/descargar_diario.py listar
python investigacion_replay_20261230/descargar_diario.py velas
python investigacion_replay_20261230/descargar_diario.py financiacion
python investigacion_replay_20261230/estrategias_diarias.py
python investigacion_replay_20261230/estrategias_diarias.py --final tendencia_7d_larga,tendencia_30d_larga,medias_10_50_larga,financiacion_7d,4h_tendencia_180_larga
```
