# C.7.20 — Cierre de validación diagnóstica conectada
Fecha: 2026-12-10. Estado: DIAGNOSTIC_VERIFIED; no autorización C.8.
Evidencia comunicada por el operador, archivos locales no accesibles directamente desde GitHub.

## Código
- dbad3f7: límite temporal configurable, 278 pruebas locales previas aprobadas.
- dba8835 / 2bc0e5f: cancelación explícita de suscripciones y pruebas de rechazo ante fallo.
- Cuatro workflows exitosos en 2bc0e5f; actualización local fast-forward confirmada.

## Diagnóstico anterior rechazado
4838 registros, BALANCE_UNVERIFIED, timeout de saldo final y error DNS al logout.
Duración del intento 333.8896192 s. No incorporar a desarrollo ni a H.
DNS y diez consultas HTTPS posteriores satisfactorias; no establecen causalidad.

## Diagnóstico posterior aceptado
Directorio data_diagnostico_c720_v3, sesión pilot_37c8f54466794be4a68547527ade6b3a.
PRACTICE; saldo inicial/final 8398.5; PILOT_ACCEPTED / ACCEPTED; returncode 0.
Un intento, 300 s solicitados, límite 600 s; duración del intento 312.8359898 s.
4899 recibidos = 5 ignorados + 4894 escritos. Cinco activos y seis tamaños observados.
Primera recepción 1796924041571598700; última 1796924341505797000.
Manifiesto SHA256 2877231afcf3e56e09fafbb9af30812e6ca59b0346f5d34862e5b11ee01fc95e.
Auditoría SHA256 6d75512b746c4a3fe618daa88e210d2f671d70985e0372dc8991167388e61ff6.
Supervisor SHA256 6f0572120bc18fe59a9192675ce4557b9255c004e76dc3ded3f1942b9e7ccfb9.
Intentos fallidos SHA256 4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945.
Auditor integral: DIAGNOSTIC_VERIFIED, cuatro archivos, 511687 bytes.
No duplicados detectados en caché, ni desorden ni timestamps sin resolver.
No prueba causal exclusiva de la corrección, ni activación real del timeout, ni reconexión real.

## Restricciones y puertas pendientes
authorizes_trades=false; authorizes_learning=false; evaluation_sealed=true;
authorizes_collection=false; coverage_certified=false.
No usar diagnósticos en desarrollo o H.
El horizonte propuesto 2026-12-10 a 2026-12-30 UTC perdió su inicio;
no congelado, no desplazar silenciosamente ni modificar constantes todavía.
Nueva ventana solo después de revisar suficiencia y disponibilidad técnica.
Pendientes: criterios de cobertura independientes de resultados predictivos,
integración del coordinador con supervisor conectado (actualmente demostración
sintética y diagnóstico standalone), prueba de integración acotada, revisión
de recursos y congelación explícita del plan. No certificar rentabilidad.
No modificar estrategia, bot.py, TOP20, exposición, guardias, expiraciones o vetos.
