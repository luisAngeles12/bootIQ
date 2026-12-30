# Protocolo: examen nuevo de diciembre a 1 minuto — 2026-12-30

Escrito antes de descargar o medir diciembre. No habilita órdenes.

- Modelo, umbral (0.56) y configuración congelados en el commit `172682fd`; no se reajusta nada.
- Datos: Binance, 1 al 29 de diciembre de 2026, posteriores a toda selección.
- IQ muestra hoy a 1 minuto con precio real solo `ETHUSD-op` (blitz, pago 80%). Equilibrio con 80%: 55.56%.
- **Prueba principal**: ETH solo, pago 80%, entrada con 2 s de retraso y salida a los 60 s, precio al segundo.
- Secundarias: BTC solo, y BTC y ETH con una operación por minuto.
- Se confirma si hay al menos 430 operaciones sin contar empates y el límite inferior unilateral del 95%, con error agrupado por día, supera 55.56%. Si el acierto lo supera pero el límite no, es no concluyente.
