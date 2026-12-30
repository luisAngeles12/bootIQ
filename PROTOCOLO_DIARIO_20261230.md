# Protocolo: estrategias de 4 horas a 1 día — 2026-12-30

Escrito antes de calcular ningún retorno. No habilita órdenes.

## Datos y universo
- Futuros USDT-M de Binance, velas de 4 h y financiación, enero de 2020 a noviembre de 2026.
- Se descargan todos los pares que existieron, incluidos los retirados. Cada día se opera entre los **30 de mayor volumen mediano de los 30 días previos**, con al menos 120 días de historia. Se excluyen pares de monedas estables. No se usa información posterior.
- Si un par deja de cotizar, la posición se cierra a su último precio.

## Periodos
- TRAIN: julio de 2020 a diciembre de 2022.
- VALIDACIÓN: enero de 2023 a diciembre de 2024.
- FINAL: enero de 2025 a noviembre de 2026. Se abre una sola vez.

Avisos: las ideas proceden de literatura pública, que ya conocía parte de TRAIN y VALIDACIÓN. En FINAL, noviembre de 2025 a agosto de 2026 se usó antes para señales intradía, no para estas ideas; septiembre a noviembre de 2026 no se ha evaluado nunca.

## Estrategias (25, sin ajuste posterior)
Con marco diario, decisión al cierre UTC:
1. Tendencia por retorno: signo del retorno de 7, 30 y 90 días.
2. Ruptura Donchian: entrada en máximo/mínimo de 20 y 55 días, salida en el contrario de 10 y 20.
3. Cruce de medias 10/50 y 20/100 días.
4. Momento relativo: compra el quinto mejor y vende el peor, 7 y 30 días.
5. Reversión relativa: compra lo que más cayó y vende lo que más subió en 1 y 3 días.
6. Financiación: vende la financiación más alta de 7 días y compra la más baja.

Con marco de 4 h, decisión en cada vela: tendencia de 42 y 180 velas, y Donchian 120/60.

Las de los grupos 1 a 3 y las de 4 h se prueban en versión larga/corta y en versión solo larga: (3+2+2+3)×2 = 20; más las relativas 2+2 = 4 y la de financiación, 1. Total: **25**.

## Cartera y costes
- Peso inverso a la volatilidad de 30 días, objetivo 20% anual por posición antes de repartir entre los 30 pares; peso máximo por par 10%; exposición bruta máxima 100%, sin apalancamiento.
- Coste por lado: 10 pb (5 de comisión y 5 de deslizamiento). Se descuenta la financiación real.
- La posición decidida al cierre se aplica desde la vela siguiente.

## Regla
- Pasa a FINAL lo que tenga Sharpe neto anual ≥ 0.5 en TRAIN y en VALIDACIÓN, y t ≥ 2 en ambos juntos.
- En FINAL se juzga el promedio a partes iguales de las que pasen: se considera confirmado con Sharpe ≥ 0.5 y t ≥ 1.645. Con 23 meses, un Sharpe verdadero de 1 solo alcanza ese t cerca del 40% de las veces: un resultado positivo que no llegue se llamará **no concluyente**, no aprobado.
- Se comparan siempre con mantener BTC y con el universo a partes iguales.
- El acierto (días y operaciones con ganancia) se informa, pero no decide.
