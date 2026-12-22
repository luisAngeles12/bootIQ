# Protocolo prospectivo de falsa ruptura MIXTO v1 — 2026-12-22

Estado: **especificación congelada, colección no habilitada**, desarrollo no confirmatorio. Sin operaciones, sin aprendizaje ni modificación de bot.py.

## Regla

GEO_FALSA_RUPTURA_2 existente, 24 velas M1 cerradas, régimen MIXTO, contexto idéntico antes de recepción. Exclusión de todos los minutos con candidatos simultáneos antes de separar régimen y disponibilidad. Etiqueta direccional observada a normalización +100 ms; empate/no verificado no es acierto. Sin umbrales nuevos de barrido, recuperación o espacio. Los datos de las tres capturas y archivos M1 son consumidos.

## Horizonte y criterios (heredados)

25 días consecutivos con una captura de 4 horas programada por día, sin reintentos o selección de días; no se evalúa a mitad de horizonte. Mínimo 200 resultados binarios, 10 días activos, cobertura 5% de las ventanas evaluadas, al menos 60% de coincidencias sobre todos los candidatos, tres bloques completos de 20 y todos los bloques completos cronológicos >=12 coincidencias. Los bloques prospectivos pueden cruzar días consecutivos, sin reordenación ni selección. Los datos parciales o no verificados no se pueden promocionar; el payout hipotético 0.75 y 0.83 exige PnL positivo, límite Wilson unilateral por encima del punto de equilibrio, bootstrap por días positivo y al menos 60% de días activos positivos. El acierto direccional no es rentabilidad real. Incluso si todos los criterios matemáticos se cumplen, el estado es REVIEW_REQUIRED, nunca autorización para operaciones.

Se reutiliza preflight del protocolo anterior: todos los slots, hashes, fuentes previas y límites temporales se verifican antes de leer etiquetas. Se exige inventario global auditado, sin pendientes, y registro externo previo del hash del plan completo. El software verifica coincidencia del hash/código; no puede certificar por sí mismo la fecha del registro externo. La colección, cuando proceda, solo puede usar PRACTICE y el supervisor de datos existente con bloqueo, estado persistente y sin reintentos automáticos.

## Por qué no se programa ahora

- La muestra disponible de contexto previo idéntico es 36/53 (67.92%) de 3167 ventanas evaluadas. Cobertura 1.67%, por debajo del 5%. A densidad observada, 25 sesiones análogas darían aproximadamente 442 candidatos frente a 1320 requeridos por cobertura; esto es una extrapolación descriptiva, no una predicción.
- El contraste histórico de los cinco activos es 127/278 (45.68%) y no confirma transportabilidad. El análisis pareado no atribuye la diferencia al precio de referencia.
- Último inventario local íntegro recibido: 181 revisiones (167 artefactos sin analizar, 9 sufijos no sellados, 3 capturas no resueltas, 1 manifiesto faltante, 1 fuente no resuelta); no se certificará con las copias parciales disponibles. La semilla visible incluye la captura completa v2; no sustituye el inventario global.
- La CLI real rechazó el inventario recibido con PRIOR_INVENTORY_NOT_CERTIFIED. No se generó ni registró ningún plan real ni se inició una colección.

## Reproducción de pruebas

`python -m unittest tests.test_validar_falsa_ruptura_prospectiva_v1 -v` (11/11 nuevas, 35/35 junto a regresiones de estabilidad, recepción, M1, geometría y entrada pareada). Se validaron horizonte fijo, rechazo por cobertura, bloque malo a pesar de promedio alto, colisiones antes de régimen/recepción, no verificados, fuente duplicada, preflight de todos los slots antes de etiquetas, inventario sin certificación y manipulación de plan. Casos favorables sintéticos solo verifican aritmética, jamás evidencia de rentabilidad.

Siguiente paso: resolver la trazabilidad del inventario con fuentes originales o una revisión autorizada, y buscar una hipótesis de desarrollo de mayor cobertura sin rebajar el umbral de 5% por el resultado visto. No iniciar PRACTICE operativa.

Comprobación adicional sobre informes consumidos (llamada pura al scorer, no preflight ni evaluación prospectiva): la sesión antigua cruza medianoche UTC y se rechaza por no pertenecer a un día fijo. Las otras dos arrojan 20/27 y cobertura 27/2121 (1.27%); estado INCONCLUSIVE por horizonte, cantidad y días insuficientes. No se reclasifican como prospectivas ni se ajusta la regla para aceptar la sesión antigua.
