# C.7.25.9.5 — Benchmark offline de recuperación unificada
Evidencia local Windows, 2026-12-12. 58/58 pruebas en 4.168 s (daa7421) y 3.758 s (2f0412c).
C722: 50329 registros, 5166994 bytes, cuatro COMPLETE. Inicial legacy 17.8736034 s (2 reconciliaciones), unified 9.1905786 s (1); final 8.8046637 / 8.8847677 s (1 cada uno); aceleración inicial 1.94477455.
C725C: 25329 registros, 2631398 bytes, COMPLETE FAILED MISSED COMPLETE. Inicial legacy 9.227995 s (2), unified 4.5606604 s (1); final 4.8745916 / 4.4380028 s (1 cada uno); aceleración inicial 2.02339008.
Ambos: OFFLINE_UNIFIED_BENCHMARK_VERIFIED, source_unchanged, journal_parity, evidence_unchanged true; transitions=[] porque los historiales ya estaban terminales. Pruebas sintéticas cubren transición RUNNING, corrupción, reloj y bloqueos.
Integración pasiva publicada 2f0412c, regresión local aprobada. Todavía no se demuestra nueva recuperación conectada ni escalabilidad real a 1920 bloques. H sellada; C8 bloqueada; no autorización de operaciones o aprendizaje.
