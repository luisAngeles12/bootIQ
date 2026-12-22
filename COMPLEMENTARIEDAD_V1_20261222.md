# Complementariedad V1: reversión opuesta + aceleración — 22-12-2026

Diagnóstico retrospectivo, NO cartera aprobada, NO autorización PRACTICE,
NO aprendizaje. Combina dos hipótesis ya examinadas sobre las mismas dos
capturas completas de 4 h; no se reajustan sus detectores. No se usan
capturas incompletas ni CSV M1 en el resultado.

Regla descriptiva: primero aplicar veto original de cada candidata
(REVERSAL_OPPOSED_30S_V1 conserva colisiones en su conjunto base;
APPROACH_ACCEL_CONTINUATION conserva veto de colisiones dentro de sus
señales). Después, por minuto UTC: dos activos diferentes se excluyen
ambos; dos direcciones contrarias se excluyen ambas; mismo activo y
dirección se cuenta una vez si etiqueta coincide, o se bloquea si
no coincide. La decisión de exclusión no usa resultado. Se conservan
planos y no verificados. No se alteran operaciones ni umbrales.
No elegir entre versiones después de observar un resultado.

## Fuentes

Se utilizan informes derivados de desarrollo previamente obtenidos con
manifiestos verificados. El programa comprueba sellos, identidad sesión/hash,
intervalos no solapados, resúmenes, vínculo SHA del informe base de presión
y cobertura. No reejecuta la captura original; no sustituye una validación
independiente. El informe de aproximación no tiene secuencia de entrada;
el contraste de coincidencias es por sesión/activo/minuto y etiqueta.

SHA256 informes base/presión/aproximación, respectivamente:
- Anterior: 2c57540c942ed0f96a8913c8ef841adb9d36199486b6287650d3f62c9560db64
  / 4734bc132d5a9c31ac7d44221e273806dc27a356f291fe2f448f01c8214176ee
  / 7db584a02709f8e672730552103d0f3330288d0d4631ffc321bf170fd20a2eb2
- Reciente: fffb8080bbac98feeeda7cae0759eb38e08db1216127892fbed15731dbaee063
  / 92fe78f855bbe796418a0e8046ea59360e82a0082f26a79713d81282a05e2519
  / 4130969c83dd4cb184184ccad2f341d2dbb616492f2dce7ab264eb633cdeaaf3

Universo común conservado: 2092 ventanas de 24 M1 evaluadas a
normalización; aceleración exige recibo e históricamente tiene 2060
ventanas elegibles. Para unión se usa 2092, no se reduce denominador
a oportunidades ya elegidas.

## Resultado

| Hipótesis | Aciertos / candidatos | Fallos | Planos | Cobertura común |
|---|---:|---:|---:|---:|
| Reversión | 14/17 (82.35%) | 2 | 1 | 0.813% |
| Aceleración | 19/28 (67.86%) | 8 | 1 | 1.338% |
| Unión | 33/43 (76.74%) | 10 | 0 | 2.055% |

Se detectó una coincidencia de mismo activo/minuto y direcciones opuestas
en sesión reciente. Ambos candidatos se excluyen (ambas etiquetas planas);
no se elimina plano por resultado. No hubo deduplicación de dirección
igual ni colisión de activos diferentes. Límite superior antes de veto:
45/2092 = 2.151%; incluso sin colisiones no alcanza 5%.

Anterior: 18/25 (72%), bloques 15/20 y 3/5 parcial.
Reciente: 15/18 (83.33%), cero completos por sesión.
En orden cronológico global (cruzando sesión solo para las señales,
nunca el contexto), bloques 15/20, 15/20 y 3/3 parcial. Dos de dos
completos alcanzan mínimo 12, faltan al menos tres completos para el
criterio previo. Wilson bilateral descriptivo 62.26% a 86.85%, no
corrige selección de hipótesis ni dependencia temporal. PnL hipotético
con stake unitario y payout .75/.83: +14.75/+17.39 unidades
(reserva conservadora trata planos/no verificados como pérdida).
No existe evidencia de fill, payout real o beneficio del broker.

## Decisión

La complementariedad aporta frecuencia descriptiva frente a cada
hipótesis por separado, pero rendimiento, frecuencia y repetibilidad
siguen sin comprobarse en datos independientes. Ninguna aprobación.
No modificar corte, cobertura mínima ni criterio de bloques para salvar
esta combinación. Mantener esta regla como hipótesis de desarrollo,
separada del protocolo prospectivo de reversión anterior. Para intentar
una evaluación independiente de la unión: fijar de antemano código,
horizonte, universo, exclusiones y criterio, y obtener capturas completas
posteriores a todas las fuentes consumidas. No hay horizonte real
registrado ni inventario certificado global. No iniciar órdenes.

Implementación: auditar_complementariedad_v1.py --pair BASE PRESSURE APPROACH
(repetir --pair por sesión). 9 pruebas nuevas y 13 regresiones focalizadas
(6 de aproximación y 7 de reversión) pasaron; no suite completa. No se
conectó al broker. No se alteró fingerprint anterior, bot operativo ni
las dos reglas estudiadas.
