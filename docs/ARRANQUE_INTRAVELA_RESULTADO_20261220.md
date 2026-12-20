# Diagnóstico causal de estabilización del arranque — 2026-12-20

## Alcance y política experimental

Nuevo `diagnosticar_arranque_intravela_v2.py`: procesamiento secuencial de una captura DEVELOPMENT_ONLY completa, con hash explícito y verificación de almacenamiento. No modifica Quality, sus alertas, la cobertura de estrategias, los criterios de admisión a H ni selección de señales. No valida frescura absoluta, sincronización del bróker, rentabilidad ni capacidad operativa.

Regla diagnóstica nueva, elegida para caracterizar el problema de arranque (no calibrada con resultados de estrategias y no congelada para evaluación independiente): bloques de 30 s alineados al primer recibo; mínimo 10 registros por cada uno de los cinco activos y timeSync, diferencia absoluta reloj local/evento <=2 s por observación, gap máximo 5 s, cambio de reloj relativo al monotónico <=100 ms, timestamps resueltos, unidades constantes, sin flags de duplicado/orden. Tres bloques completos consecutivos para registrar primera estabilidad. Solo confirma con observación posterior al límite, incluyendo los fallos de esa observación; bloque final sin confirmación no se promueve. Un salto reinicia racha; no sintetiza registros. Una alerta de límite puede registrarse en ambos bloques adyacentes; conteos de motivos no representan fallos únicos. Un acuerdo de relojes no es latencia de red. No usar como filtro de señales.

## Reproducción con capturas ya consumidas

| Sesión | Registros | Bloques cerrados | Inestables | Consistentes sin confirmar racha | Estabilidad observada | Primera confirmación |
|---|---:|---:|---:|---:|---:|---|
| pilot_f15d0cc15b414e229917e3169e9c69d6 | 233416 | 480 | 480 | 0 | 0 | No observada |
| pilot_cc024bbb62914649bc163477aea1eb34 | 233533 | 478 | 28 | 16 | 434 | 540.094 s, secuencia 9374 |

Manifiestos: anterior f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c; actual 3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4. No bloques vacíos omitidos en ambas; 1 y 426 registros de bloque no cerrado respectivamente. Los 434 bloques no son operaciones ni prueba de que cada tick sea fresco. La primera captura queda sin confirmación bajo esta política por desacuerdo reloj/evento; no inferir causa (p. ej. reloj de máquina frente a retraso externo).

## Integración

El informe de piloto incluye `startup_diagnostic` compacto, generado en la misma lectura de registros de auditoría. Conserva el estado existente de aceptación de disponibilidad, no modifica captura, subscripciones, temporizadores, saldo, ni supervisor. Los detalles por bloque siguen disponibles vía CLI con `--development-sha`. Cualquier uso futuro como puerta de recogida requiere protocolo prospectivo específico, verificación de referencias de tiempo y pruebas controladas independientes; ninguna reclasificación de datos históricos.

## Pruebas

123 pruebas focalizadas aprobadas en entorno offline con configuración simulada mínima (CANDLE_TIME=60, MODO_CUENTA=PRACTICE, TIPOS_MERCADO=['turbo']). Incluye 10 pruebas nuevas de arranque y pruebas de piloto/recepción/supervisor, calidad, reconstrucción y comparadores. No se ejecutó la suite completa ni conexión en directo. No se escriben credenciales ni configuración productiva.

No modifica estrategias ni habilita PRACTICE operativo o REAL; evaluation_sealed=true, authorizes_learning=false, authorizes_trades=false.
