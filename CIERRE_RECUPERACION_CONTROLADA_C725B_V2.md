# C.7.25.8 — Interrupción controlada C725B

Evidencia local aportada el 12 de diciembre de 2026, código 788eba6, Windows, PRACTICE.
Dataset data_diagnostico_reanudable_c725b.

Dos pilotos aceptados: 12685 y 12612 registros, balance inicial/final 8398.5 en ambos.
Interrupción Ctrl+C durante el tercer piloto; KeyboardInterrupt en piloto y coordinador.
Inspector: UNRESOLVED_RUNNING_REVIEW_REQUIRED, locks_acquired=true, current_index=2,
dataset_unchanged=true, heartbeat STOPPED, 25297 registros, 2604696 bytes verificados.

Recuperación tras esperar 59.79 s hasta el cierre del tercer intervalo:
- PASSIVE_RESUME_DIAGNOSTIC_PARTIAL_RECONCILED.
- COMPLETE, COMPLETE, FAILED, MISSED.
- Transición explícita índice 2 RUNNING -> FAILED.
- Digest antes: eac1ed8107bbd5ccfa31db82d33a4e92101c73490819a6e5448609ea50d04fcc.
- Digest de la recuperación antes de registrar MISSED: 3b5d44012a3f7dd60435f6347d2281174eb68dd3f930e2d3e0cbd2a2dfdaee1c.
- evidence_unchanged=true, 25297 registros completos verificados, 2604696 bytes.
- new_blocks=[], final_reconciliation_seconds=5.640000000000327.

La recuperación exige que el RUNNING haya vencido y excluye el intervalo actual.
Por tanto, al cerrar el tercero, el cuarto ya está activo y no existe un intervalo futuro.
Esto concuerda con restart_plan y ResumableCoordinator.status. No se demuestra
continuidad conectada posterior a recuperación. No se cambia esta política ni la
ventana de admisión para aprobar el ensayo.

Próximo ensayo separado: interrumpir el primer bloque, recuperar durante el segundo
una vez vencido el primero, registrar el segundo MISSED cuando venza, y verificar
captura en el tercero y cuarto si la conexión y las comprobaciones lo permiten.
No reutilizar el horizonte C725B. C8 no autorizada; H sellada; sin operaciones ni aprendizaje.
