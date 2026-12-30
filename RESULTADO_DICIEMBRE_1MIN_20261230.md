# Resultado: examen nuevo de diciembre a 1 minuto — 2026-12-30

**No confirmado.** Con datos posteriores a toda selección, la señal de 1 minuto queda por debajo del equilibrio con retraso de entrada realista. No se conecta a PRACTICE ni a ninguna cuenta. Protocolo previo: `PROTOCOLO_DICIEMBRE_1MIN_20261230.md` (commit `23af725f`).

## Disponibilidad en IQ Option (consulta de solo lectura en PRACTICE, 30 de diciembre)
- `BTCUSD-op` y `ETHUSD-op` siguen a Binance: correlación 1.00 y 0.99 en velas de 1 minuto.
- Entre los tipos turbo y blitz, la única cripto pura listada fue `ETHUSD-op` en blitz, con pago del 80% (equilibrio 55.56%). `BTCUSD-op` solo apareció en binary (82%). La consulta no incluye opciones digitales ni la lista de expiraciones, y el catálogo puede cambiar.

## Diciembre (1 al 29), pago 80%
| Configuración | Retraso | n | Acierto | Límite inferior | Sesiones de 20 en ganancia |
|---|---|---|---|---|---|
| **ETH (prueba principal)** | **2 s** | **538** | **53.35%** | **49.40%** | **38.5%** |
| ETH | 0 s | 538 | 55.58% | 51.50% | 50.0% |
| ETH | 5 s | 534 | 54.68% | 50.54% | 42.3% |
| BTC | 2 s | 554 | 53.07% | 49.92% | 33.3% |
| BTC y ETH, una por minuto | 2 s | 760 | 53.03% | 50.19% | 39.5% |

La prueba principal pierde de media 0.96 apuestas por sesión.

## Lectura
- El acierto en velas baja con el tiempo: ETH 58.1% (mayo a agosto), 56.1% (septiembre a noviembre), 56.5% (diciembre); BTC 59.9%, 56.9% y 55.2%.
- En diciembre, 2 segundos de retraso bastan para pasar de rozar el equilibrio a perder.
- Con unas 540 operaciones el margen de error es de varios puntos: no se descarta una ventaja pequeña, pero no hay evidencia de que supere el pago del 80%.

## Decisión
No operar esta señal. `sombra_cripto_1min.py` queda solo como herramienta de medición; el modelo guardado se creó con scikit-learn 1.10.0 y no se ha probado en Python 3.10.
