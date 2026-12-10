# C.7.22 — Diagnóstico ampliado de cobertura

Fecha 2026-12-10. Evidencia comunicada por operador, no inspección remota de archivos locales. HEAD 2394caf, cuatro workflows exitosos.

- Root data_diagnostico_integral_c722_780; plan [1796931000,1796931900), un bloque de 900 s, un intento.
- PILOT_ACCEPTED / INTEGRAL_DIAGNOSTIC_VERIFIED; etiqueta heredada SYNTHETIC_RECORDED.
- Sesión pilot_fdfcfe3e596747ab98a809b625b63d07.
- PRACTICE, saldo inicial y final 8398.5, sin error de saldo.
- 12624 aceptados = 5 ignorados + 12619 escritos; 11850 mercado, 769 timeSync.
- Captura 780.2250134 s; CPU de un núcleo 9.129978375030651%; cola máxima 9.
- Dos segmentos gzip, 1304171 bytes comprimidos; evidencia verificada 1310392 bytes.
- Primera recepción 1796931010493440800; última 1796931790497284600.
- Manifiesto SHA256 eb62501e3c51488344ee6ff27753bb8f0ba89e8e25ee20350e1192b094061f71.
- Auditoría SHA256 d7647f1310affafcf89edb738ac013957c253bc8d63f41a6dc9a9a34940099c4.
- 12595 NO_DIAGNOSTIC_FLAG, 24 FLAGGED exclusivamente WARMUP_OR_RECOVERY.
- 14/15 minutos con presencia bruta y 14/15 con presencia sin bandera en los 30 pares y timeSync; sufficient=true, reasons=[]; requisitos provisionales 12 y 10 superados.
- Hueco interno máximo observado entre los flujos 1.234 s (timeSync). Cero duplicados detectados, fuera de orden y timestamps sin resolver según auditoría.

## Alcance y pendientes
Un bloque individual satisface criterios provisionales de presencia, no demuestra continuidad, latencia absoluta, rentabilidad ni cobertura de horizonte. Mantener diagnósticos separados de desarrollo y H. Antes de C.8: validar múltiples bloques, recuperación, costes de reconciliación acumulada, recursos, congelación explícita de horizonte futuro y criterios. No autoriza recopilación de desarrollo, operaciones ni aprendizaje. H sellada.
