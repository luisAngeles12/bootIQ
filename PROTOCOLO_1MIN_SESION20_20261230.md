# Protocolo: opción binaria de 1 minuto en sesiones de 20 — 2026-12-30

Escrito antes de calcular aciertos. No habilita órdenes.

## Pregunta
¿Existe una estrategia con expiración de 1 minuto que deje ganancia en sesiones de 20 operaciones? Se busca en mercado real, porque en OTC ya se midió azar (modelo a 1 minuto: 49.9–50.1%).

## Mercados
- **Forex real** (HistData, velas M1 de precio bid, sin volumen; sustituye a Dukascopy, cuyo servidor limitaba la descarga; cambio hecho antes de ver datos): EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, EURJPY; enero de 2025 a noviembre de 2026, de lunes a viernes. Nunca usado en este proyecto.
- **Cripto real** (Binance, 20 pares ya descargados), noviembre de 2025 a noviembre de 2026.

## Etiqueta
La señal se decide al cierre de la vela t. Entrada en la apertura de t+1 y salida en su cierre. Empate = devolución (0). Pago supuesto 85%, equilibrio 54.05%. Es un sustituto de la liquidación del broker, no la liquidación misma. Como control de retraso se mide también entrar una vela después.

## Periodos
| | TRAIN | VALIDACIÓN | FINAL |
|---|---|---|---|
| Forex | 2025-01 a 2025-12 | 2026-01 a 2026-06 | 2026-07 a 2026-11 |
| Cripto | 2025-11 a 2026-04 | 2026-05 a 2026-08 | 2026-09 a 2026-11 |

FINAL se abre una sola vez y solo para lo que pase.

## Estrategias por mercado (17)
Reglas fijas, cada una como seguimiento y como contraria (8×2 = 16):
1. Color de la última vela. 2. Tres velas seguidas del mismo color. 3. Cinco seguidas.
4. Vela mayor que 2 desviaciones de las 60 previas. 5. Vela mayor que 3 desviaciones.
6. Cierre fuera de Bollinger 20/2. 7. RSI 14 fuera de 20/80. 8. Ruptura del máximo o mínimo de 60 velas.

Más un modelo de árboles (1) con retornos, volatilidad, posición en el rango, velas, volumen, hora, media del mercado y, en cripto, flujo comprador. Opera cuando la probabilidad estimada de una dirección es ≥ 0.56. En TRAIN se juzga con predicción cruzada por meses.

## Regla
- Una operación a la vez por par.
- Pasa a FINAL si tiene al menos 430 operaciones en TRAIN y en VALIDACIÓN, acierto > 54.05% en TRAIN, y en VALIDACIÓN límite inferior unilateral del 95% (error agrupado por día) > 54.05%.
- FINAL se confirma con la misma condición de VALIDACIÓN, repartiendo el 5% entre las que pasen.
- La meta del 60% se compara con el resultado, no sustituye a la regla.

## Sesiones
Para lo que se mida se forman sesiones de 20 operaciones consecutivas y se informa el porcentaje que termina en ganancia (con 85% de pago hacen falta 11 aciertos sin empates) y su resultado medio. Una sola sesión no aprueba ni descarta una estrategia.
