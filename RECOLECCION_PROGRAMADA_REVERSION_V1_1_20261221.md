# Recolección programada PRACTICE solo datos (21-12-2026)

Supersede el diseño temporal no registrado de
VALIDACION_PROSPECTIVA_REVERSION_V1_20261221.md. Ningún horizonte
real iniciado, por tanto la revisión ocurre antes de observar datos
nuevos. Se detectó incompatibilidad: el supervisor y receptor
permiten hasta 14400 s de contexto profundo, pero el plan anterior
exigía un span de 17100 s. No se aumenta el límite de captura ni se
mezclan sesiones. Se conserva candidata y criterios de resultado.

## Plan revisado (REVERSAL_PROSPECTIVE_V1_1)

- 25 días UTC consecutivos (supera el mínimo de 20), una franja
  de 6 h por día. Una captura de 14400 s por franja, 15000 s de
  timeout supervisor, span observado mínimo 13500 s (3 h 45 min).
  Gracia de inicio 600 s desde inicio de franja. 100 h nominales
  planeadas, no se promete obtener 200 señales. 128 MiB máximo
  por sesión, espacio libre mínimo 2048 MiB; límite acumulado
  nominal 3200 MiB de captura más reserva y otros artefactos.
- Se mantienen 200 binarias, 10 días activos, cobertura >=5%
  de todas las ventanas, porcentaje y criterios de bloques/PnL.
  Cambiar duración y número de franjas es una decisión de
  ingeniería prospectiva, no reajuste de estrategia.
- El validador exige todos los 25 slots y fingerprint de 43
  módulos incluyendo recolector, supervisor, piloto y receptor.
  Un plan antiguo se rechaza; no se ha registrado ningún plan real.
- El recolector invoca exclusivamente el supervisor PRACTICE existente,
  con un intento por sesión, modo profundo y presupuesto acotado.
  No importa la API de órdenes, no calcula señales ni etiquetas
  y no abre evaluación. Verifica identidad del único piloto aceptado,
  saldo sin cambios, manifiesto SHA y preflight temporal sin etiquetar.
- Estado persistido en schedule.json antes de lanzar, ledger.json
  se genera exclusivamente con franjas aceptadas. Bloqueos de
  raíz y de checkout, no duplicar ejecución. Si se cierra entre
  franjas, se puede reabrir y continuar en la siguiente dentro de
  gracia. Si se interrumpe durante captura, falta una franja,
  cambia el código o se pierde conexión, no repetir ni sustituir
  una sesión: bloquear horizonte y preservar evidencia.
- En Windows se puede mantener el proceso activo (espera acotada
  hasta siguiente franja) o usar una tarea del Programador de tareas
  que lo invoque con --once a intervalos <=5 min, evitando instancias
  paralelas. No se ha instalado tarea en el PC ni se cambia
  configuración de suspensión. Equipo encendido y conectado
  durante todas las franjas; el piloto ya activa prevención de
  suspensión durante captura. Un proceso hijo residual por apagado
  debe revisarse antes de otro horizonte; nunca se relanza aquí.

## Uso futuro (no ejecutar ahora)

Inventario global auditado, plan preregistrado externamente con
hash y datos de configuración PRACTICE son requisitos previos.
Los flags --run y PRACTICE son obligatorios; no opera con REAL.

    python recoger_reversion_programada_v1.py --plan PLAN.json --plan-sha SHA --inventory INVENTARIO.json --root data_reversion_programada --run

Opcional --once: revisa una franja y retorna si aún no corresponde;
nunca espera al día siguiente. El ledger producido sirve al
validador al finalizar el horizonte. No modifica el bot operativo.

## Comprobaciones

246 pruebas focalizadas offline (9 nuevas) aprobadas con configuración
mínima simulada. En particular simulación completa de 25 franjas,
un único lanzamiento por día, reanudación, espera/no espera, pérdida
de franja, timeout, interrupción tras persistir intención y cambios
del plan. No se ejecutó ninguna conexión real al broker ni una
captura de cuatro horas durante estas pruebas. No suite completa.

El inventario explícito visible sigue dando PRIOR_INVENTORY_NOT_CERTIFIED;
no se ha inventado certificación global. Queda por auditar fuentes
restantes del PC y generar/registrar un plan real antes de iniciar
la recogida. No existe evidencia nueva de mejora predictiva ni autorización
de operaciones. Estado: infraestructura de recogida y validación
preparada offline; ejecución live no comprobada.
