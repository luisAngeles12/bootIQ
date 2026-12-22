# Diagnóstico de prefijo interrumpido — REVERSAL_OPPOSED_30S_V1

21-12-2026. Desarrollo solamente. Sin aprobación, operaciones ni aprendizaje.

Se analizó un tramo anteriormente excluido por INCOMPLETE de
`pilot_2ea404b643b34b7a88df290c8ced8f17`, SHA256 de manifiesto
`09aa26c1356bf2219f251202ccaa2358fb4fb3fc019614d893172b4fcd44ce41`.
Se confirmó que verify() rechaza la sesión y verify_sealed_prefix()
verifica los 83 338 registros de sus nueve segmentos sellados. No se
modificó el manifiesto. No se completó, concatenó ni promovió la sesión.
El motivo de interrupción y posible sesgo de selección impiden tratarla
como una captura independiente.

En un proceso local aislado se reutilizaron compare(...,
impulso_contextual=True), audit() de auditar_presion_intravela y
diagnose() de evaluar_reversion_contraria_v1. Solo para este diagnóstico,
las comprobaciones de admisión de COMPLETE en los dos primeros módulos
se sustituyeron en memoria por un gate de este único path/hash exacto y
verify_sealed_prefix(); se conservaron el resto de comprobaciones de
integridad, causalidad, etiquetas, detectores y colisiones. Los informes
intermedios no se incorporaron al evaluador prospectivo ni al ledger.
No se añade ese override al repositorio, ni se modifica el código
congelado o de producción.

## Resultado

| Métrica | Valor |
|---|---:|
| Ventanas evaluadas de 24 M1 | 300 |
| Contexto idéntico al recibo | 284 |
| Contexto incompleto al recibo | 16 |
| Contexto idéntico a normalización | 300 |
| Referencia reversión bruta | 8/22 (36.36%) |
| Referencia reversión sin colisiones | 6/14 (42.86%) |
| Colisiones excluidas de referencia | 8 (2 aciertos, 6 discrepancias) |
| Candidata no solapada | 1/1 (100%) |
| Planos o no verificados en candidata | 0 |
| Cobertura sobre 300 ventanas | 0.333% |
| Cobertura sobre referencia única | 7.143% |
| Wilson bilateral 95% descriptivo candidata | 20.65%–100% |
| Bloques completos de 20 | 0 |

En las dos sesiones completas ya consumidas el resultado sigue siendo
14 coincidencias, 2 discrepancias y 1 plano de 17 (82.35% conservador);
la captura breve no aporta señales. No se incorpora el 1/1 parcial
a la evaluación de sesiones completas. La cobertura completa histórica
es 17/2092 (0.813%); el diagnóstico adicional de 1/300 (0.333%) sigue
muy por debajo del mínimo prospectivo de 5%. No hay evidencia suficiente
para aceptar ni declarar rendimiento sostenible. El objetivo de 200
binarias no se resuelve con un 100% de una sola observación.

## Decisión

Conservar regla y umbrales. No repetir selección en datos consumidos ni
cambiar el denominador. No promover esta candidata a órdenes PRACTICE.
Necesita nuevas capturas completas con horizonte prerregistrado; no se
ha certificado inventario ni iniciado horizonte. Las 7 pruebas unitarias
del evaluador congelado se ejecutaron nuevamente y pasaron; el nuevo
diagnóstico ejecutó replay real local sin conexión al broker.
