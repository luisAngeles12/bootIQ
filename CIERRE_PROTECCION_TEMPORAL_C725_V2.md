# C.7.25.9.7 — Cierre temporal y verificación incremental
Windows, commit 8fda035: 62/62 pruebas en 4.145 s. Nuevas pruebas de vencimiento durante verificación, retroceso del reloj respecto a evidencia, mutación y verificación única aprobadas.
Benchmark híbrido: 1916 bloques simulados, cuatro nuevos sintéticos con verificación real, 50600 registros, 2515732114 bytes. Inicial 48.8121527 s; pasos 7.6639942,9.1830383,8.4918875,8.3662445 s; final 29.7530004 s. 3832 llamadas simuladas, 8 reales frente a 12 anteriores. Evidencia histórica intacta.
Tiempo incremental 42.6117609 -> 33.7051645 s, reducción aproximada 20.90%. Reloj simulado, no prueba de cumplimiento conectado. Comprobación temporal previa al commit no garantiza duración física de escritura. Pendiente validación conectada optimizada.
C8 bloqueada, H sellada, sin autorización de operaciones ni aprendizaje.
