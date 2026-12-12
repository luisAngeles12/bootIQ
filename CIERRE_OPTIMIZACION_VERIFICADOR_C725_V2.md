# C.7.25.9.4 — Optimización de verificación

Commit funcional y pruebas: 2aac308. Cuatro workflows GitHub exitosos. Windows: 186 pruebas aprobadas en 4.531 s, incluyendo cinco pruebas nuevas.
Dataset data_diagnostico_multibloque_c722_v2: 50329 registros, 5166994 bytes, dataset_unchanged=true. Las aserciones locales de registros, bytes e integridad pasaron.
Reconstrucción sin perfilador: 9.0974589 s, 5532.204 registros/s.
Perfil anterior y nuevo: 28.066 -> 10.879 s (61.24% reducción); llamadas 39972537 -> 4132199 (89.66% reducción); verify 25.601 -> 8.497 s; add anterior 19.655 s frente a verify_quality 3.156 s. deepcopy ya no figura en top 25 acumulado.
Se conserva copia defensiva de escritura; verificación de lectura usa cálculo de calidad sin copia de payload. No se omiten hashes, canonicalidad ni comparación de anotaciones.
Proyección aproximada a 24.26 millones de registros: 73 minutos para reconstrucción a velocidad observada. No es ensayo de escala real; la referencia previa sin perfilador usaba inspect, no reconstruct, por lo que no es comparación controlada.
Pendiente: doble reconciliación de reinicio, admisión con reloj fresco, escalabilidad a horizonte extendido. H sellada, C8 bloqueada, sin cambios de estrategia ni autorización de operaciones o aprendizaje.
