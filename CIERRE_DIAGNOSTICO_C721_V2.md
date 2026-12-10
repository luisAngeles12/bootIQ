# C.7.21 — Validación integral conectada
Fecha: 2026-12-10. Evidencia local comunicada por el operador; no acceso remoto directo a los archivos.
Código 04de32b, cuatro workflows exitosos y fast-forward local confirmado.

## Admisión rechazada correctamente
data_diagnostico_integral_c721: bloque [1796924700,1796925600).
DIAGNOSTIC_NOT_ACCEPTED, journal FAILED, reason SUPERVISOR_STOP_INSUFFICIENT_DIAGNOSTIC_TIME.
No conexión observada. Preservar evidencia.

## Diagnóstico integral aceptado
data_diagnostico_integral_c721_v2; bloque [1796925600,1796926500).
PILOT_ACCEPTED, SYNTHETIC_RECORDED (etiqueta heredada del ciclo pese a captura conectada), INTEGRAL_DIAGNOSTIC_VERIFIED.
Sesión pilot_35d91dc18ea14d4baca6f514fbe2529f.
PRACTICE, balance inicial/final 8398.5, sin error de balance.
4894 recibidos = 5 ignorados + 4889 escritos; 4593 mercado y 296 timeSync.
Captura 300.2050338 s; CPU de un núcleo 8.650337961121823%; cola máxima 8.
Primera recepción 1796925610245280500; última 1796925910238381900.
Manifiesto SHA256 72fab640b1987f9e8d5615b4d78cdc6504ebec680055f1ecd1131696c980d00a.
Auditoría SHA256 771bc0d0340119a9948623b45f7568f3cf2fca2fb8f765f3dd68421da4e97273.
Evidencia verificada 510810 bytes; no equivale a inventario acumulado.
Un bloque registrado de uno previsto para el diagnóstico. Cinco activos, seis tamaños y timeSync.
4865 NO_DIAGNOSTIC_FLAG, 24 FLAGGED exclusivamente WARMUP_OR_RECOVERY.
6/15 minutos con presencia bruta completa y 6/15 con presencia sin bandera.
sufficient=false; RAW_MINUTES_INSUFFICIENT y QUALITY_MINUTES_INSUFFICIENT esperados.
Presencia por minuto no equivale a minuto continuo, frescura ni ventaja predictiva.

## Pendientes antes de C.8
Validar duración cercana al bloque completo bajo presupuesto real, incluyendo cierre.
Validar criterios de suficiencia propuestos sin consultar resultados predictivos.
Completar y probar ejecución prolongada, recuperación, recursos y rendimiento de reconciliación acumulada.
Congelar una ventana futura explícita; no desplazar silenciosamente fechas anteriores.
Separar diagnósticos de desarrollo y H. Corregir etiqueta heredada antes de producción experimental.
No se ha certificado cobertura ni rentabilidad. No autoriza C.8, operaciones o aprendizaje. H sellada.
