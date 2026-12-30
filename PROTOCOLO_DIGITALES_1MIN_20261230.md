# Protocolo: opciones digitales de 1 minuto

Escrito el 30 de diciembre de 2026, antes de ver ningún precio digital. No se envían órdenes.

## Qué cambia frente a las binarias

El acierto de una dirección a 1 minuto en el strike del momento (SPT) es el mismo que en una binaria de 1 minuto.
Lo que cambia es el pago: depende del strike y del segundo de compra. El precio de compra, sobre 100, es también el
acierto mínimo para no perder. El proyecto no tiene precios digitales históricos, así que hay que leerlos en PRACTICE.

## Lo ya medido a 1 minuto en mercado real

Datos HistData (precio bid). Acierto en entrenamiento / validación y pago mínimo que necesita el peor de los dos.

| Regla | Entrenamiento | Validación | Pago mínimo | Validación entrando 1 vela tarde |
|---|---:|---:|---:|---:|
| Divisas, contra una vela de 3 desviaciones | 53,22 % | 53,58 % | 88 % | 51,47 % |
| Divisas, contra una vela de 2 desviaciones | 52,15 % | 52,68 % | 92 % | 51,18 % |
| Divisas, puntaje RSI y Bollinger | 52,03 % | 52,63 % | 92 % | 51,1 % |

Parte de ese acierto puede ser rebote del precio bid y no movimiento cobrable. El tramo final (julio a noviembre de
2026) de estas reglas a 1 minuto sigue sin abrirse.

## Paso 1: precios

`python revisar_digitales_1min_practice.py` lista, por activo, el pago y el acierto mínimo de cada strike de 1 minuto.

## Paso 2: decisión, fijada antes de ver los precios

1. Si ningún activo de mercado real ofrece el SPT de 1 minuto por debajo de 53,2, la dirección en digitales queda
   descartada con las reglas actuales y no se abre el tramo final.
2. Si alguno lo ofrece, se abre una sola vez el tramo final de «contra una vela de 3 desviaciones». Avanza a sombra solo
   si el límite inferior del 95 %, agrupado por días, supera el precio de compra observado.
3. Los strikes alejados del precio se estudian solo si el margen (call + put − 100) es menor que en el SPT. Hace falta
   grabar precios nuevos con su resultado y al menos 430 casos por grupo; un pago alto por sí solo no es ventaja.
4. En OTC no hay regla con ventaja medida, así que su pago se anota pero no habilita nada.

Una lectura es una foto de un momento: que cumpla el punto 2 permite seguir midiendo, no operar.
