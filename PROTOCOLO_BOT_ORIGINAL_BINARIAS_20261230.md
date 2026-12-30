# Protocolo: bot original en binarias reales a 1 minuto — 2026-12-30

Escrito antes de ejecutar el bot sobre estos datos. No habilita órdenes ni modifica archivos operativos.

- **Bot**: código operativo sin cambios (TOP20, 181 velas, estrategias, ranking y Cerebro), mediante `replay_operativo_offline_v1.py`, sin memoria histórica.
- **Activos**: los de turbo fuera de OTC que IQ mostró el 30 de diciembre y tienen equivalente en HistData: EURGBP, EURJPY, EURUSD, GBPCAD, GBPJPY, GBPUSD, NZDUSD, USDJPY, XAUUSD, XAGUSD, petróleo WTI y Brent, e índices FR40, GER30, HK33, JP225, UK100, US100 y US500.
- **Datos**: velas M1 bid. Los huecos de hasta 5 minutos se rellenan con la última cotización, porque el bot exige velas seguidas; una vela rellenada no se usa para liquidar.
- **Muestra**: tramos de 6 horas (06 a 12 y 12 a 18 UTC, laborables), de enero de 2025 a junio de 2026, elegidos por calendario y evaluados cada 5 minutos. DESARROLLO es 2025 y VALIDACIÓN es enero a junio de 2026.
- **Etiqueta**: entrada en la apertura de la vela siguiente a la señal y salida en su cierre. Pago 85%, equilibrio 54.05%.
- **Se mide**: todas las candidatas, la ganadora del ranking y cada estrategia, además de la dirección contraria.
- **Regla**: avanza con al menos 430 operaciones en cada periodo, acierto sobre 54.05% en DESARROLLO y límite inferior del 95% sobre 54.05% en VALIDACIÓN. Lo que avance se examina una sola vez en julio a noviembre de 2026.
- **Sesiones**: bloques consecutivos de 20 de la ganadora del ranking.
