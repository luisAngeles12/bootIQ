# Candidata congelada REVERSAL_OPPOSED_30S_V1 (21-12-2026)

Estado: CANDIDATA DE DESARROLLO, sin aprobación ni prueba independiente.
Se fija la hipótesis hallada retrospectivamente en
PRESION_INTRAVELA_PREENTRADA_20261221.md. No ajustar por activo,
hora, dirección, régimen, porcentaje o resultado. Conservar la
misma unión de 20 detectores de CONFLUENCIA_CONTEXTUAL_20261221.md,
los sellos y el veto de mercado existente. Dentro de la unión sin
conflictos, requerir REVERSAL y movimiento previo neto de 30 s
contrario a la señal bajo la regla estricta de recibo de
auditar_presion_intravela.py. No emplear cotizaciones posteriores
a la primera observación objetivo. No clasificar ausencia de
segundos como plano. No usar la etiqueta para decidir.

Unidad: sesión, activo y minuto. Como diagnóstico no solapado, eliminar
TODAS las colisiones de minuto del conjunto de referencia de reversión,
incluida una candidata que coincide con una referencia no seleccionada.
No escoger activo ganador. Se conserva también el resultado bruto,
las colisiones, los planos y no verificados. Comparación de cobertura
y precisión contra referencia no solapada. La regla no crea operación
ni altera producción. El evaluador recibe informes derivados de desarrollo;
para nuevas capturas se deben reejecutar ambos análisis sobre manifiestos
verificados y no confiar en informes aportados sin fuente.

## Prueba en las dos capturas originales (ya consumidas)

| Fuente | Referencia única aciertos/binarios | Candidata bruta | Candidata única | Planos única |
|---|---:|---:|---:|---:|
| Anterior | 31/58 | 10/11 | 8/8 | 0 |
| Reciente | 30/51 | 7/11 | 6/8 | 1 |
| Total | 61/109 (55.96%) | 17/22 (77.27%) | 14/16 (87.50%) | 1 |

23 candidatos brutos; seis excluidos por colisión con una referencia
de reversión (3 coincidencias y 3 discrepancias). Quedan 17 candidatos
únicos (16 binarios, un plano), 17/111 = 15.32% de la referencia única.
Sobre las 2092 ventanas de 24 M1 evaluadas de ambas sesiones,
17/2092 = 0.81%; la cobertura depende del denominador, no debe
confundirse el 15.32% con cobertura de todas las ventanas.
El 87.50% es un diagnóstico retrospectivo del subconjunto
no solapado, no prueba independiente. Comparación de seis colisiones
no busca escoger ganadores. Cero bloques completos de 20;
menos de 20 binarios por sesión, criterios de repetibilidad NOT_MET.

## Tercera captura verificada

pilot_e587edc3aafd4fb38ca5d55b07630f1b,
manifiesto 920396ff1ca93a2de48e25da9fc764a56b9312cefbb4ed19e114a88c09f39c4f.
Captura corta de arranque 14615 registros, 900 s planificados.
Se reejecutó el comparador de familias con --impulso-contextual
y luego la auditoría de segundos contra la captura original.
Cobertura 24 vacía, cero candidatos, no porcentajes.
Es imposible formar 24 minutos previos y un objetivo en esa sesión.
No unir sesiones, reducir calentamiento ni reutilizar contexto ajeno.
Añadir el informe al evaluador conserva exactamente 14/16 y marca
falta de muestra adicional. Esta fuente ya fue utilizada para
diagnóstico de arranque; no cuenta como holdout.

## Qué falta antes de una evaluación independiente

No repetir más pruebas de selección sobre estas tres capturas.
Mantener el criterio de PROTOCOLO_VALIDACION_INDEPENDIENTE.md:
200 resultados no solapados, horizonte prefijado de al menos 20 días UTC,
10 días activos, cobertura y criterios de resultado allí descritos.
Para esta regla intravela el protocolo debe usar observaciones de segundos,
no CSV M1. Definir horizonte y fuente de captura antes de observar
resultados de nueva evaluación, auditar fecha máxima de TODOS los datos
previamente consumidos y congelar código, manifestación de sesiones,
costes hipotéticos y reglas estadísticas (incluido bootstrap por día).
La aceptación independiente no está implementada ni simulada por este
evaluador. No hay prueba de fill o retorno real. No ejecutar órdenes.
La referencia de cobertura de 5% del protocolo no se declara superada:
el universo de todas las ventanas es inferior al 1% y cualquier cambio
de denominador requiere especificación prospectiva.

Como diagnóstico de factibilidad, 17 candidatos únicos en ocho horas
de capturas originales equivale a unos 2.1 candidatos/hora en este
conjunto. A esa densidad, 200 exigirían alrededor de 94 h de datos
repartidas en días; no es previsión de cobertura futura ni motivo para
detener al alcanzar un porcentaje favorable. No pedir otra captura
aislada de cuatro horas como validación del 60%.

## Reproducción

    python evaluar_reversion_contraria_v1.py PRESSURE_PREV PRESSURE_RECENT PRESSURE_ARRANQUE

228 pruebas focalizadas offline (7 nuevas) aprobadas con configuración
mínima simulada. No suite completa, no conexión al broker. No se
modifican estrategias operativas, no se habilitan operaciones,
aprendizaje ni evaluación independiente.
