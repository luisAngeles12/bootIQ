# Prueba prospectiva corta de arranque intravela (solo desarrollo)

## Procedimiento

Desde la rama bootiq-v3-auditoria, con la configuración local PRACTICE:

    python supervisor_intravela_v2.py --startup-probe --seconds 900 --attempts 1 --total-timeout 1200 --root data_intravela_arranque

Modo opcional sin cambios en el supervisor ordinario: 900 segundos de recogida, un solo proceso, sin reanudación ni modo extendido. Se descarta el resultado si llega tras el límite de supervisión (1200 segundos; la verificación local no se interrumpe por temporizador). Nunca enlaza otra captura automáticamente ni coloca órdenes.

Para un piloto de disponibilidad aceptado, el supervisor comprueba la identidad del piloto, saldo inicial/final, sellos, manifiesto completo y hash, relee los registros y exige coincidencia del resumen calculado con el informe del piloto. El estado STARTUP_PROBE_CONFIRMED requiere:

- Duración observada entre primer y último recibo de al menos 870 s (900 menos un bloque de 30 s).
- Primera estabilidad observada y última racha de tres bloques cerrados consistente.
- Ningún fallo registrado en el último bloque no cerrado, y todos los streams vistos dentro de 5 s del último recibo.

STARTUP_PROBE_UNCONFIRMED indica que el piloto de disponibilidad fue aceptado pero no se cumplió la nueva regla experimental. STOP_UNVERIFIED indica evidencia insuficiente o inválida. No afirmar estabilidad actual de la conexión a partir del estado terminal: describe solo la última observación registrada. No se cambia Quality existente ni se reetiquetan datos. El umbral no es una certificación de frescura y no se usa para selección de estrategias, para aprendizaje ni para operaciones.

## Ensayo histórico descriptivo (no prospectivo)

Se procesaron los primeros 900 s desde el primer recibo de cada una de las dos capturas ya verificadas y usadas en desarrollo, sin crear nuevos manifiestos ni ejecutar el supervisor sobre tales prefijos.

| Captura | Registros | Primera estabilidad | Estado al final del prefijo | Bloques cerrados: inestables / consistentes / estabilidad |
|---|---:|---|---|---|
| pilot_cc024bbb62914649bc163477aea1eb34 | 14994 | 540.094 s | NOT_CONFIRMED | 17 / 4 / 8 |
| pilot_f15d0cc15b414e229917e3169e9c69d6 | 14686 | No observada | NOT_CONFIRMED | 30 / 0 / 0 |

En la captura reciente los seis streams presentaron desacuerdo reloj/evento en el último bloque parcial. Una primera confirmación no implica persistencia. El diagnóstico no permite distinguir reloj local de demora externa.

## Pruebas

133 pruebas focalizadas offline aprobadas, 10 nuevas: fin de sesión con fallo/stream silencioso, estado vacío, captura sintética completa de 900 s, captura demasiado corta, fallo terminal después de estabilidad, hash/resumen alterado, parámetros inválidos, fallo de proceso, resultado fuera de plazo. Configuración privada simulada mínima (CANDLE_TIME=60, MODO_CUENTA=PRACTICE, TIPOS_MERCADO=['turbo']). No se ha ejecutado una conexión fresca al bróker ni la suite completa. Los prefijos históricos no se consideran datos independientes. No se modifican estrategias ni habilitan órdenes o aprendizaje.
