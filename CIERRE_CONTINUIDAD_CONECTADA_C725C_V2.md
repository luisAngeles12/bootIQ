# C.7.25.8 — Continuidad conectada C725C
Evidencia local aportada el 12 de diciembre de 2026; ejecutable previamente validado en Windows, PRACTICE.
Dataset data_diagnostico_reanudable_c725c.
Primer piloto aceptado: 12675 registros, 780.185657 s, balance 8398.5 inicial/final, manifest d46e3f42f0d27ce93d5a3733098b4de03e545559027c5cf7e62bad6bc3ef8aaa.
Ctrl+C durante índice 1: KeyboardInterrupt en piloto y coordinador.
Inspector: UNRESOLVED_RUNNING_REVIEW_REQUIRED, locks_acquired=true, current_index=1, heartbeat STOPPED, dataset_unchanged=true, 12675 registros, 1315100 bytes verificados.
Digest previo deca2bb02553edc41fa875bf482f56e41fa41a7453dd12bff3283a1e6eaa43de.
Espera hasta vencimiento 155.47 s. Recuperación: índice 1 FAILED; digest posterior a transición 024163344a52193e19d0d129a5123b50f0dde44f123a3e1bffe1153f20669798; evidence_unchanged=true; next_future_index=3, next_future_start=1797101100.
Índice 2 MISSED. Índice 3 piloto aceptado: 12654 registros, 780.2373863 s, manifest e72c7a40efdb955c119658cdd1b738a2551866603a9249393703cdd856805ad3; balance 8398.5 inicial/final. Ciclo 804.672 s.
Final PASSIVE_RESUME_DIAGNOSTIC_PARTIAL_RECONCILED, 2 COMPLETE, 1 FAILED, 1 MISSED, 25329 registros, 2631398 bytes verificados, reconciliación 9.25 s.
Continuidad conectada tras interrupción controlada comprobada, incluyendo nueva captura y reconciliación. No equivale a cuatro bloques completos ni certificación de cobertura. No se ha demostrado escalabilidad a 1920 bloques, rentabilidad, continuidad de ticks, latencia verificada ni capacidad predictiva. H sellada; C8 no autorizada; operaciones/aprendizaje no autorizados. No se cambia el horizonte, configuración de estrategias ni política de admisión. Evidencia basada en salida local aportada, no ejecución remota independiente.
