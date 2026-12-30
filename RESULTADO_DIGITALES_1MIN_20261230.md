# Resultado: opciones digitales de 1 minuto

Lectura en PRACTICE del 30 de diciembre de 2026, 19:16 UTC, con `revisar_digitales_1min_practice.py`. Sin órdenes.
Reglas de decisión: `PROTOCOLO_DIGITALES_1MIN_20261230.md`, publicado antes de ver los precios.

## Precios en el strike del momento (SPT), vencimiento de 1 minuto

| Activo | Pago | Acierto mínimo | Margen (call + put − 100) |
|---|---:|---:|---:|
| EURUSD-op, USDJPY-op | 85 % | 54,0 % | 8,0 |
| GBPUSD-op, EURJPY-op, GBPJPY-op, XAUUSD-op, ETHUSD-op | 83 % | 54,6 % | 9,2 |
| EURUSD, GBPUSD, USDJPY, EURJPY, GBPJPY y ETHUSD en OTC | 83 % | 54,6 % | 9,2 |

En GBPJPY-OTC y ETHUSD-op IQ no identificó la duración de las tablas; el SPT pagaba igual en todas.

## Decisión según el protocolo

1. Ningún activo de mercado real bajó de 53,2 en el SPT. La dirección a 1 minuto en digitales queda descartada con las
   reglas actuales. El tramo final de julio a noviembre de 2026 no se abrió.
2. Los otros strikes con precio en ambos lados tienen un margen de 9,2 a 24,7, nunca menor que el del SPT. No cumplen la
   condición para estudiarlos. Algún strike vecino cuesta menos de 53,2, pero su probabilidad de ganar no es la del SPT:
   el lado contrario se encarece en la misma medida.
3. El pago máximo es 233 % (precio 30): los strikes lejanos nunca pagan más, aunque casi nunca ganen.

Con la mejor regla medida (53,2 %) y el mejor pago visto (85 %), el resultado esperado es −1,6 % de lo apostado, unas
−0,3 apuestas por sesión de 20. Sin ventaja (50 %) y pagando 83 %, −8,5 %, unas −1,7 apuestas por sesión.

## Límites

Es una sola lectura, en fechas de fiestas, y los pagos cambian. No se midieron resultados de operaciones digitales.
