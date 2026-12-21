# Validador prospectivo REVERSAL_OPPOSED_30S_V1 (21-12-2026)

Infraestructura offline; no candidato aprobado, no operaciones.
Se preserva la regla congelada de 19bf671. Implementado
validar_reversion_prospectiva_v1.py para plan de horizonte fijo,
preflight de todas las capturas antes de calcular etiquetas y
evaluación matemática. El plan no se ha registrado ni iniciado.

## Protocolo

- Inventario previo completo y auditado, frontera máxima real incluida;
  no se permite certificar automáticamente a partir de ficheros visibles.
  Se exigen los seis hashes conocidos, no duplicados y máximo consistente.
- Plan de 20 días UTC consecutivos, una franja de seis horas UTC por día,
  con al menos 4 h 45 min de span observado por captura. Se define día
  inicial y hora UTC antes de recoger; no se modifica después de ver
  etiquetas. Son decisiones de diseño, no calibradas.
- SHA del plan, inventario y 36 módulos de código (lista explícita).
  Registrar externamente el plan antes del inicio, no confundir hash
  autocontenido con prueba de fecha. El ledger posterior exige exactamente
  una captura por franja, incluyendo todas las franjas; ningún reemplazo
  retrospectivo ni descarte de resultados adversos. Falta de franja
  bloquea la evaluación. El fichero de inventario declara la auditoría
  externa; el código no tiene acceso a todos los datos del usuario
  ni puede demostrar la autenticidad de esa declaración por sí solo.
- Preflight de todas las sesiones: hash, manifiesto completo, marcas
  de no operación/aprendizaje, intervalos de recibo y evento contenidos
  en la franja y posteriores a la frontera, no duplicados, duración
  y conteos. Luego replay y diagnóstico intravela desde fuente raw;
  no aceptar resultados precalculados proporcionados por un tercero.
  La ejecución se bloquea antes del fin del horizonte.
- Selección no solapada en la referencia de reversión, colisiones
  excluidas como en la candidata congelada. Se requieren >=200
  etiquetas binarias y >=10 días activos, 20 slots completos.
  Denominador de cobertura = TODAS las ventanas de 24 M1 evaluadas
  (no solo señales de reversión); mínimo 5%. No cambiarlo para salvar
  una candidata con baja densidad.
- Aciertos / todos los seleccionados >=60%; planos y no verificables
  no cuentan como aciertos (no verificables además bloquean conclusión).
  Límite Wilson unilateral 95% descriptivo, supera break-even en ambos
  escenarios hipotéticos de payout 0.83 y 0.75; unit stake, no compounding,
  plano/no verificado tratado conservadoramente como pérdida.
  Bootstrap por día de calendario completo, semilla 71321, 5000
  repeticiones; límite de percentil 5% de PnL medio por señal >0.
  Incluye días vacíos, >=60% de días activos positivos y diferencia
  de PnL y de PnL medio contra referencia no solapada.
- Bloques cronológicos de 20 seleccionados entre días del horizonte
  (distintos del diagnóstico de desarrollo que reinicia por sesión);
  >=3 completos y todos los completos con >=12 coincidencias.
  Parciales y fallos se conservan. Resultados por activo y día.
- INCONCLUSIVE por insuficiencia/muestra inválida, FAIL por umbrales no
  alcanzados con muestra suficiente. Si cumple los umbrales, REVIEW_REQUIRED,
  no aprobación automática. La revisión externa debe verificar preregistro,
  inventario completo, dependencia temporal y evidencia. Incluso si supera
  todo, no autoriza dinero real ni operaciones PRACTICE por sí solo.
  No existe prueba de fill, payout real o retorno neto.

## Inventario realmente comprobado

Se verificaron las tres capturas y los tres CSV visibles, 492564 registros
en total (incluyen eventos crudos y 11000 velas históricas M1).
Frontera máxima conocida: 2026-12-20 17:51:00 UTC
(1797789060000000000 ns). Inventario explícito adjunto
inventario-reversion-visible.json; no certifica la frontera global
porque pueden existir otros datos históricos consumidos en el PC.
La generación de plan se probó con ese inventario y se bloqueó con
PRIOR_INVENTORY_NOT_CERTIFIED, como corresponde.

Ensayo de la función matemática con los dos informes ya consumidos
(NO independiente): 17 seleccionados, 14 coincidencias, 2 discrepancias,
1 plano, 0.8126% cobertura (17/2092), tasa conservadora 82.35% (14/17),
INCONCLUSIVE por n insuficiente, días insuficientes, horizonte incompleto
y cero bloques completos. También incumple cobertura 5% y límite de
bootstrap PnL positivo en ambos payouts. No se declara candidato listo.
No continuar reoptimizando la hipótesis para ajustar estas etiquetas.

## Reproducción y pruebas

El validador no conecta al broker ni recoge datos, no ejecuta órdenes.

    python validar_reversion_prospectiva_v1.py --inventory INVENTARIO_AUDITADO.json --create AAAA-MM-DD --utc-hour HORA
    python validar_reversion_prospectiva_v1.py --inventory INVENTARIO_AUDITADO.json --plan PLAN.json --plan-sha SHA --ledger LEDGER.json

Ledger: lista de objetos con day (fecha UTC AAAA-MM-DD de la franja),
path y sha256 de manifiesto. El plan debe guardarse y registrarse antes
de recoger. No se ha creado un plan real por falta de inventario global
y disponibilidad de nuevas capturas.

237 pruebas focalizadas offline (9 nuevas), configuración simulada.
Se probaron umbrales matemáticos con 20 jornadas sintéticas, muestra
pequeña, falta de franja, captura ya usada, pérdida, dato no verificable,
manipulación del plan, frontera anterior inconsistente y bloques entre
días. No se ha ejecutado el pipeline de un horizonte real completo,
no es suite completa ni conexión al broker.
