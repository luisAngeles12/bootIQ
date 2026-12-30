# Resultado: EURGBP a 5 minutos con los precios de IQ Option

Ejecutado en PRACTICE el 30 de diciembre de 2026 con `probar_eurgbp_iq_practice.py`, sin órdenes.
Regla: `PROTOCOLO_EURGBP_IQ_20261230.md`. Equilibrio 52,91 % con pago del 89 %.

IQ solo entregó velas desde el 1 de noviembre de 2026, no desde el 1 de julio.

| Estrategia | Todo lo entregado | Límite 95 % | Nuevo, desde 14 nov | Límite 95 % | Nuevo, 1 min tarde |
|---|---:|---:|---:|---:|---:|
| Modelo 5 min | 59,29 % (226) | 52,71 % | 57,39 % (176) | 49,95 % | 52,66 % (169) |
| Contra 3 velas, 00-04 h UTC | 56,75 % (289) | 51,25 % | 59,61 % (203) | 52,68 % | 59,70 % (201) |

## Lectura

- El tramo nuevo supera el equilibrio en las dos: parte de la regla cumplida.
- El límite del total no lo supera en ninguna: **la regla no se cumple y ninguna queda aprobada**. Hay pocas operaciones.
- El modelo pierde casi todo si se entra un minuto tarde. Bajó de 65 % en noviembre a 54 % en diciembre.
- El catálogo mostró EURGBP-op turbo **cerrado** en ese momento y un único valor de vencimiento, `[60]`. No está
  comprobado que IQ permita comprar 5 minutos en este activo ni a qué horas.
- La entrada supuesta es la apertura de la vela, no un precio de compra observado.

## Cambio respecto al protocolo

El protocolo exigía el límite del total para pasar a sombra. Se abre la sombra igualmente, solo para reunir datos, porque
no envía órdenes y falta saber si el activo se puede comprar. No cuenta como aprobación.
