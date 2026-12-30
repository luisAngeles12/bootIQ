# Protocolo: confirmación de las candidatas de la búsqueda 88 %

Escrito el 30 de diciembre de 2026, después de abrir el tramo final de `PROTOCOLO_BINARIAS_88_20261230.md`, donde ninguna
de las 9 finalistas quedó confirmada, y antes de medir los datos de esta prueba. No se envían órdenes.

## Candidatas, sin cambiar nada

1. `EURGBP:1m:modelo>0.58|siempre:favor`
2. `EURGBP:5m:modelo>0.6|siempre:favor`
3. `EURGBP:5m:propio3>2|00-04h:contra`
4. `GBPJPY:5m:propio1>4|siempre:contra`

Se eligieron porque con precio medio y 2 segundos de retraso siguieron sobre su equilibrio en el tramo final.

## Datos independientes

- Enero de 2023 a diciembre de 2024. No intervinieron en la búsqueda de 1 y 5 minutos por activo. El modelo se entrena
  solo con 2025, igual que en la búsqueda, y se aplica hacia atrás.
- Aviso: las reglas de grupo a 5 minutos o más de `binarias.py` sí usaron 2023 y 2024 como entrenamiento.
- Señal con velas bid de HistData; resultado con precio medio (bid + ask) por tick, entrando 2 segundos tarde.

## Regla

Se confirma en este paso si hay al menos 430 operaciones y el límite inferior, repartiendo el 5 % entre las 4, supera el
equilibrio (52,91 % en EURGBP, 53,19 % en GBPJPY). Se informa también cada año y la entrada a 0 y 5 segundos.
Lo que pase va a sombra con los precios y pagos de IQ, sin órdenes. Lo que no pase se descarta.
