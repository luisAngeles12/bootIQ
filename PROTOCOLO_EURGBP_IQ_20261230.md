# Protocolo: EURGBP a 5 minutos con los precios de IQ Option

Escrito el 30 de diciembre de 2026, antes de ver ninguna vela de IQ de estos activos. No se envían órdenes.

`probar_eurgbp_iq_practice.py` descarga de IQ las velas de EURGBP-op, EURUSD-op y GBPUSD-op desde el 1 de julio de 2026
y aplica, sin cambios, las dos estrategias confirmadas en `RESULTADO_BINARIAS_88_20261230.md`. El modelo está entrenado
solo con 2025 (`modelos_experimentales/eurgbp_5min_v1.json`).

- Tramo nuevo: desde el 14 de noviembre de 2026. Ninguna prueba lo ha usado.
- Desde el 1 de julio sirve para saber si los precios de IQ dan lo mismo que HistData.
- Equilibrio: 52,91 % con pago del 89 %. Si el pago observado es otro, se usa el observado.

Una estrategia pasa a sombra en vivo si el límite inferior del 95 % desde el 1 de julio supera el equilibrio y el acierto
del tramo nuevo también lo supera. Si el tramo nuevo queda por debajo, no pasa, aunque el total sea bueno.
Con menos de 430 operaciones nuevas, el tramo nuevo solo permite seguir en sombra; no aprueba la estrategia.
