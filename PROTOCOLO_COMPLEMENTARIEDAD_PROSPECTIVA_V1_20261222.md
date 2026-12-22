# Protocolo prospectivo de complementariedad V1 — 22-12-2026

Infraestructura de evaluación independiente potencial; no horizonte real
registrado, no capturas nuevas, no órdenes, no aprendizaje. La unión
retrospectiva 33/43 (76.74%) y dos bloques 15/20 queda intacta, no es
evidencia independiente. No se relaja cobertura 5% pese a 2.055% histórica.

## Inventario explícito ampliado

inventario-complementariedad-visible.json añade las fuentes de los cuatro
ZIP históricos de PORTABILIDAD_CONFLUENCIA_M1_20261221.md y el manifiesto
del prefijo interrumpido ya analizado. Se reabrieron los ZIP, se verificaron
SHA y 77 CSV / 271000 filas; se comprobó paridad de conteos, hashes y
último cierre M1 con las entradas del seed. 81 hashes únicos: 77 CSV,
3 pilotos completos y 1 prefijo sellado incompleto. Este último no
certifica su sufijo. El seed contiene metadatos, no precios ni credenciales.

El inventario local previamente recibido tiene 93 fuentes únicas,
181 ítems de revisión pendientes, y solo 3 de esos 77 CSV. Faltaban
74 CSV conocidos; se añade su metadata verificable al seed, pero no
se modifica ni certifica aquel inventario. El reporte real aún produce
PRIOR_INVENTORY_NOT_CERTIFIED. Las 181 revisiones no se declaran resueltas.
El inventariador existente admite este seed con --seed, no hace falta
alterar su comportamiento ni sustituir la semilla anterior.

## Protocolo separado

validar_complementariedad_prospectiva_v1.py crea un plan sobre el
colector existente, con 25 franjas UTC consecutivas de seis horas,
una captura de cuatro horas por día, mínimo 3h45 span. Valida todos
los controles anteriores de plan, frontera, código y certificación,
y requiere nuevas fuentes conocidas de seed con metadatos y cotas
consistentes. Registra hash de los 43 módulos de captura/replay existentes
más cinco archivos de complementariedad y seed. Se exige registrar
externamente hash y fecha antes del primer slot. Ningún plan real creado.

Modo --collect --run: utiliza colector anterior, PRACTICE obligatorio,
bloqueo de checkout, una ejecución por día, estado asociado al hash
del plan completo de unión, no a un plan de reversión aislado. Revalida
código e inventario antes de cada lanzamiento. No ejecuta órdenes ni
calcula señales para decidir cuánto capturar.

La evaluación exige horizonte terminado y todos los 25 slots intactos;
hace preflight de todos antes de abrir etiquetas. Reejecuta comparación,
presión y aproximación sobre la misma captura verificada. Aplica los
vetos de cada candidata y el veto cruzado de complementariedad, sin
cambiar el universo ni ajustar parámetros. Toda ventana debe estar
dentro de su slot. No aceptar informes derivados como entrada prospectiva.
No se modifica el protocolo anterior de reversión.

## Criterios sin cambio

>=200 etiquetas binarias, >=10 días activos, >=5% cobertura del universo
24 M1 evaluado a normalización, >=60% conservador, >=3 bloques completos
de 20 y todos los completos >=12. No verificados bloquean conclusión.
Wilson unilateral sobre el punto de equilibrio hipotético de .75 y .83,
PnL hipotético positivo, bootstrap por día y >=60% días activos positivos.
Comparación descriptiva con reversión sin alterar el filtro. Solo
INCONCLUSIVE, FAIL o REVIEW_REQUIRED; nunca alta automática ni aprobación
PRACTICE operativo. Los cálculos no son fill ni beneficio real.

## Pruebas

40 pruebas focalizadas: 10 nuevas del plan/score, 9 de unión y 21 de
validación/recolección de reversión. Todas pasaron localmente. Incluyen
muestra sintética suficiente (REVIEW_REQUIRED, nunca autorizado), tasa
favorable con cobertura baja (FAIL), muestra pequeña (INCONCLUSIVE),
hash, cambios de umbral/código, fuente conocida omitida, metadatos,
inventario sin certificar y una última franja inválida que impide
cualquier replay. No suite completa ni captura live. Ningún código
operativo ni reglas de detección modificados.

Siguiente requisito externo: auditar el inventario global de la máquina
local y registrar un horizonte nuevo antes de recolectar. No se puede
crear un plan real ni comprobar tercer/cuarto bloque independiente con
los datos retrospectivos disponibles.
