# C.7.25.9.2 — Referencia de escalabilidad
Mediciones locales aportadas en Windows el 12 de diciembre de 2026 mediante inspect(), con locks_acquired y dataset_unchanged verdaderos en los cuatro casos.

| Dataset | COMPLETE | Registros | Bytes verificados | Segundos |
|---|---:|---:|---:|---:|
| data_diagnostico_multibloque_c722_v2 | 4 | 50329 | 5166994 | 15.0923 |
| data_diagnostico_reanudable_c725 | 3 | 38022 | 3962426 | 11.3772 |
| data_diagnostico_reanudable_c725b | 2 | 25297 | 2604696 | 7.6120 |
| data_diagnostico_reanudable_c725c | 2 | 25329 | 2631398 | 7.4926 |

Total 138977 registros, 14365514 bytes, 41.5741 s, 11 bloques. Proyección lineal provisional a 1920 bloques completos: ~24.26 millones de registros, ~2.51 GB verificados y ~7257 s por inspección completa. No es medición a escala real ni incluye toda evidencia fallida, metadatos adicionales o degradación de disco.

## Causa estructural revisada
persist() llama restart_plan(), que ejecuta registry._reconcile() sobre la historia completa. La entrada de GuardedSyntheticCycle crea ResumableVerifier, que vuelve a ejecutar registry._reconcile() y reconstruye snapshots. Son dos recorridos semánticos completos en una reanudación; las instantáneas y comprobaciones de inventario añaden trabajo. Además, el cálculo de next_future_index puede quedar obsoleto durante una reconciliación larga. La proyección de inspect() no equivale al tiempo total de reanudación.
Prioridad: medir por componente con perfil offline, después evaluar eliminación de trabajo duplicado bajo un único conjunto de bloqueos y recalcular admisión con reloj fresco. No confiar en caché persistida no autenticada, no omitir comprobación final ni relajar intervalos. No se cambia código funcional en este informe. C8 bloqueada; H sellada.
