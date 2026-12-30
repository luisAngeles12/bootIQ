# Protocolo: sombra en vivo de EURGBP a 5 minutos

Escrito el 30 de diciembre de 2026, antes de registrar ninguna señal. `sombra_eurgbp_5min.py` no envía órdenes.

Registra cada señal de las dos estrategias, sin cambiarlas: segundo de entrada, precio de IQ en ese momento, si el turbo
estaba abierto, su pago y el resultado a los 5 minutos contra ese precio.

- Solo cuentan las señales comprables: turbo abierto, pago conocido y entrada en los primeros 10 segundos.
- Aprobación de cada estrategia: al menos 430 comprables y límite inferior del 97,5 % (dos estrategias), agrupado por
  días, sobre el equilibrio del pago medio observado. No se decide antes de las 430.
- Descarte anticipado: menos de 50 % de acierto tras 200 comprables.
- Si IQ no ofrece 5 minutos en EURGBP-op, o el activo está cerrado cuando salen las señales, se descarta aunque acierte.
