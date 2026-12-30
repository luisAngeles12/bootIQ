# Protocolo: binarias reales y OTC, vencimientos de 1 a 60 minutos — 2026-12-30

Escrito antes de descargar los activos nuevos o medir nada. No habilita órdenes.

## Grupos, datos y pago supuesto (de la lista de IQ en PRACTICE, 30 de diciembre)
| Grupo | Activos | Pago | Equilibrio |
|---|---|---|---|
| forex | EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, EURJPY, EURGBP, EURCHF, GBPJPY, USDCHF, NZDUSD, EURCAD, GBPCAD, GBPCHF, CADCHF | 87% | 53.48% |
| materias | XAUUSD, XAGUSD, WTIUSD, BCOUSD | 87% | 53.48% |
| indices | SPXUSD, NSXUSD, GRXEUR, UKXGBP, FRXEUR, JPXJPY, HKXHKD, ETXEUR | 87% | 53.48% |
| cripto | 20 pares de Binance ya descargados | 82% | 54.95% |
| otc | 180 activos del historial propio | 85% | 54.05% |

Forex, materias e índices: HistData, velas M1 bid, de 2023 a noviembre de 2026. A 1 minuto se usa solo desde 2025, por volumen. Se excluye de 16 a 19 h de Nueva York (apertura del spread).

## Periodos
| | TRAIN | VALIDACIÓN | FINAL |
|---|---|---|---|
| forex, materias, índices | hasta 2025-12 | 2026-01 a 2026-06 | 2026-07 a 2026-11 |
| cripto | 2025-11 a 2026-04 | 2026-05 a 2026-08 | 2026-09 a 2026-11 |
| otc | 2026-06-19 a 2026-07-03 | 2026-07-15 a 2026-08-27 | 2026-08-28 a 2026-10-02 |

Avisos: en OTC todo el periodo ya se había usado para otras señales. En cripto FINAL ya se abrió a 1 minuto, así que cripto a 1 minuto no se repite.

## Pruebas
- Vencimientos de 1, 5, 15, 30 y 60 minutos. Se forman velas de esa duración; se decide al cierre y se predice la vela siguiente completa.
- Las 16 reglas y el modelo de `minuto_binario.py`, sin cambios (umbral 0.56). Hasta 17 × 24 = 408 pruebas.
- Control de ejecución: el mismo resultado entrando un minuto tarde (15 segundos no es medible con velas M1). A 1 minuto se usa la vela siguiente.

## Regla
- Avanza: al menos 430 operaciones en TRAIN y VALIDACIÓN, acierto sobre el equilibrio en TRAIN, límite inferior del 95% sobre el equilibrio en VALIDACIÓN y, en vencimientos de 5 minutos o más, acierto entrando un minuto tarde sobre el equilibrio en VALIDACIÓN.
- FINAL se abre una sola vez para lo que avance, repartiendo el 5% entre todas. Se confirma con al menos 430 operaciones y límite inferior sobre el equilibrio.
- Se informa cualquier resultado, también si no avanza nada.
