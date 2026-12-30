# Protocolo: búsqueda amplia en binarias que pagan 88 % o más

Escrito el 30 de diciembre de 2026, antes de medir. No se envían órdenes. Pagos tomados del catálogo turbo de IQ en
PRACTICE de ese mismo día.

## Activos y vencimientos

| Activo de IQ (serie de HistData) | Pago | Equilibrio | Referencias que pueden adelantarse |
|---|---:|---:|---|
| EURGBP-op | 89 % | 52,91 % | EURUSD / GBPUSD |
| GBPJPY-op | 88 % | 53,19 % | GBPUSD × USDJPY, EURJPY |
| XAGUSD-op | 89 % | 52,91 % | XAUUSD, EURUSD |
| UKOUSD-op (BCOUSD) | 88 % | 53,19 % | USDCAD, SPXUSD |
| FRANCE40 (FRXEUR) | 89 % | 52,91 % | GRXEUR, SPXUSD |
| GERMANY30 (GRXEUR) | 89 % | 52,91 % | FRXEUR, NSXUSD, SPXUSD |
| HONGKONG33 (HKXHKD) | 88 % | 53,19 % | JPXJPY, NSXUSD |

SPX/Gold (89 %) no tiene serie equivalente. Vencimientos de 1 minuto y de 5 minutos, los del tipo turbo.

## Qué se busca (`buscar_88.py`), activo por activo

- Movimiento propio de 1, 2, 3, 5, 10, 20 y 60 minutos, en desviaciones: umbrales 1,5, 2, 2,5, 3 y 4.
- Diferencia entre el movimiento de cada referencia y el propio, a 1, 2 y 5 minutos, con los mismos umbrales.
- Cada señal a favor y en contra, y con nueve filtros: ninguno, seis bloques de 4 horas UTC, volatilidad alta y baja.
- Un modelo por activo con todas esas variables, a umbral 0,54, 0,56, 0,58 y 0,60. En entrenamiento se evalúa con
  predicción cruzada en tres bloques seguidos.

Las reglas clásicas y las 16 de redes ya se midieron en conjunto (`RESULTADO_BINARIAS_OTC_REDES_20261230.md`).

## Periodos

Entrenamiento 2025; validación enero a junio de 2026; final julio al 13 de noviembre de 2026, sin abrir a 1 minuto.
Se excluye de 16 a 19 h de Nueva York.

## Decisión

1. Avanza lo que tenga al menos 430 operaciones y límite inferior del 95 % (agrupado por días) sobre el equilibrio de su
   pago, en entrenamiento y también en validación.
2. Con miles de pruebas alguna avanza por azar. La misma búsqueda se repite con resultados sorteados para saber cuántas.
3. Las 10 con mejor límite en validación, como máximo una por activo, vencimiento y tipo de señal, abren el tramo final
   una sola vez repartiendo el 5 %. Se confirma con 430 operaciones y límite inferior sobre el equilibrio.
4. HistData da solo el precio bid. Lo confirmado debe repetirse con precio medio por segundo y entrada 2 segundos tarde.
   Hasta entonces no es una estrategia aprobada. También se muestra el resultado entrando un minuto tarde.
