# BootIQ V3 — 6.10.7-F4.7
## Decisión de cierre de desarrollo V1 — 2026-12-09

Estado: NO_CANDIDATE. Investigación retrospectiva de desarrollo, no validación independiente.
PRACTICE únicamente. No autoriza operaciones, aprendizaje productivo ni cambios en bot.py,
estrategias, thresholds, TOP20, límites de exposición, guardia temporal, expiración o vetos SUCIO/CAOTICO.

### Evidencia registrada
- Dataset desarrollo V1: 21070 velas, cinco activos OTC, 20654 oportunidades,
  20645 etiquetas resueltas incluyendo FLAT; 9 MISSING. Intervalo
  [1796508900,1796762280) UTC. Manifest SHA256
  44e6b5a5cf204506084546530b1e2cd93c2e0f9fcf71e1a084172f52db6d8473.
- F1: referencias simples sin ventaja económica; M4 268/545 (49.17%).
- F2: 40 variables causales; cinco constantes en desarrollo.
- F3: M5–M8 sin ventaja económica global.
- F4.2: persistencia/reversión condicionadas sin ventaja robusta.
- F4.3: seis familias aisladas sin ventaja económica.
- F4.4: regímenes y selectores; ninguna combinación rentable en los cuatro selectores.
- F4.5: patrones con dirección redundante respecto al último retorno.
  Hipótesis exploratoria TREND_DOWN:COMPRESSION:REJECTION_CONFIRM:REVERSAL:
  29 WIN, 10 LOSS, WR 74.36%, PnL 14.07/11.75 unidades a payout .83/.75.
  Cobertura descriptiva aproximadamente .21%; tres jornadas, no cuatro selectores rentables.
  No promover ni seleccionar retrospectivamente activos o variantes.
- F4.6: seis modelos incrementales; 12307 oportunidades, 12134 binarias,
  dos ventanas predictivas. 180 combinaciones, cero positivas a ambos payouts,
  cero WR >=60%. I4 AUC .502680, Brier .250363; neutral .25.
  Todos los modelos entrenados empeoran Brier frente a neutral en universo completo.
  Reporte local de predicciones SHA256
  931ae99fd43296611214004f6675437a155e826b1c4d2411881d6f4f7eeac655.
  Hash observado después de generar resultados, no compromiso previo.
- Validación técnica acumulada F2–F4: 417 pruebas específicas aprobadas
  según ejecuciones locales; no equivale a evidencia de rentabilidad.
  Workflows de commit 38cdbbfcf5088f4bcc6563b45d499669257113f4: cuatro exitosos.

### Decisión
Cerrar la búsqueda de configuraciones adicionales sobre desarrollo V1.
Conservar módulos de investigación y referencias; ningún candidato pasa a G.
H permanece reservada. No hay autorización para ejecutar operaciones adicionales.
El resultado no demuestra imposibilidad universal de predecir precios ni garantiza
que más datos permitan llegar a 60%. Tampoco prueba paridad con ejecución real.

### Transición: nueva investigación de calidad y disponibilidad de datos
Antes de diseñar otro modelo, inventariar interfaces del repositorio para datos
intravela, reloj del servidor, latencia observable, payout y estado del activo.
Distinguir información efectivamente disponible en tiempo de decisión de
información publicada después. No asumir acceso a ticks históricos, precios de
llenado o payout histórico. No enviar órdenes para obtener estos datos.

Nueva captura de desarrollo: intervalo exclusivamente posterior al corte V1;
inicio mínimo 1796762280, revisar máximos de todos los datasets antes de fijarlo.
Separar carpeta y manifiestos de V1; registrar fuente, UTC, hashes, duplicados,
huecos, desconexiones, resolución temporal y calidad del reloj. Capturas de
desarrollo se consideran consumidas y nunca se reutilizan como evaluación H.
Proponer horizonte fijo de al menos 20 días UTC completos para desarrollo
antes de analizar resultados; si faltan datos, declarar insuficiencia.
La captura no debe tocar memoria, balances ni estrategias; nunca REAL.

Antes de abrir cualquier futura evaluación independiente, aplicar sin cambios
PROTOCOLO_VALIDACION_INDEPENDIENTE.md: candidato congelado, horizonte fijo,
200 resultados binarios no simultáneos, 20 días UTC, 10 días activos,
cobertura >=5%, WR >=60%, límites de incertidumbre y PnL positivo a ambos
payouts. No relajar gates para rescatar hipótesis. Evaluación fallida consume
su conjunto. La nueva etapa comienza con auditoría de disponibilidad, no con
un modelo ni una orden.
