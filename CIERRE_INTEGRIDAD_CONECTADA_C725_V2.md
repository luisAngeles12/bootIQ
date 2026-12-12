# C.7.25.7.2 — Integridad conectada C725

## Evidencia local comunicada el 12 de diciembre de 2026
Código probado: 788eba6. Windows, PRACTICE, 52 pruebas locales aprobadas.
Dataset: data_diagnostico_reanudable_c725.
Horizonte fijo UTC epoch [1797048900,1797052500), cuatro intervalos de 900 s, captura objetivo 780 s, un intento por bloque.

| Índice | Estado persistido | Registros | Bytes comprimidos |
|---|---|---:|---:|
| 0 | COMPLETE | 12697 | 1323910 |
| 1 | COMPLETE | 12671 | 1316253 |
| 2 | COMPLETE | 12654 | 1322263 |
| 3 | FAILED | 6393 (parciales) | 663241 |

El bloque 3 terminó por SESSION_LOST, CAPTURE_INTERRUPTED, RETRY_CONNECTION_LOST y RETRY_LIMIT. Actividad 452.572304 s, accepted=6398, ignored=5, written=6393, consumer_alive=false, highwater=11. No se establece la causa de transporte subyacente.

## Reconciliación independiente local
FAILED_REVIEW_REQUIRED; locks_acquired=true; horizon_position=AFTER; dataset_unchanged=true.
Tres bloques verificados, 38022 registros y 3962426 bytes. El SHA-256 del registro fue 64da2ba0f34229179fe4621ac6a40909a6aee5306b75c41132193c3285617a3b.
Segmento parcial: 6393 registros, recuento, hashes crudo/comprimido y tamaños crudo/comprimido coincidentes. Total observado 44415 registros; los 6393 parciales no se contabilizan como evidencia COMPLETE.
Heartbeat STOPPED, un archivo válido y cero inválidos; carácter informativo.

## Alcance
Integridad de evidencia conectada tras pérdida de sesión: comprobada mediante salida local aportada. No se certifica cobertura, continuidad tras recuperación conectada, escalabilidad ni capacidad predictiva. No se autoriza recopilación C8, operaciones o aprendizaje. H sellada. No se mueve el horizonte vencido ni se modifica la política de reintentos. Próximo paso: reconciliación final del horizonte existente sin conexión, seguida de diagnóstico separado de continuidad conectada con interrupción controlada.
