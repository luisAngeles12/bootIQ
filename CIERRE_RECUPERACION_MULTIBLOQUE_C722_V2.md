# C.7.22 — Recuperación de diagnóstico multibloque interrumpido

Evidencia de consola comunicada por el operador el 2026-12-11; archivos locales no inspeccionados directamente por el asistente.
HEAD local 870a370, cuatro workflows exitosos.
Root data_diagnostico_multibloque_c722; plan fijo [1796933700,1796937300), cuatro bloques, un intento por bloque.

## Interrupción
Bloque 0 COMPLETE, 12759 registros, 1321120 bytes de evidencia.
Sesión pilot_8ac10df26c5e46a2a01f6e5b62100dab.
Manifiesto SHA256 06cb0d5da022d8181758a873b56f03cf89bf968a6c414fe69f1968618020715e.
Auditoría SHA256 9f7206d7ce9ff36a0db6386242a430160d000aa29a30d2e2f5cf6150066b57aa.
Bloque 1 RUNNING; supervisor RUNNING; piloto PILOT_PENDING; manifiesto INCOMPLETE.
Segmento parcial de 4743666 bytes, 3550 líneas JSON legibles, 3335 mercado y 215 timeSync, cero líneas inválidas observadas.
Primera recepción 1796934621623087400; última 1796934839605074200; intervalo observado 217.9819868 s.
Bloques 2 y 3 no iniciados. Causa original desconocida.

## Recuperación
Comando recuperar_diagnostico_multibloque_v2.py --root data_diagnostico_multibloque_c722 --confirm-recovery.
Resultado INTERRUPTION_RECORDED, interrupted_index=1.
Original progress SHA256 f3827dafa0c8d5c74d14a1dac543867f7a2b68789a7d396a3b1d1446140f41d7.
Segmento parcial SHA256 ed996e8fcee8196d854fe48d2f8569e558dedec2502271f78cd559b6f7efc23f.
Registro original incluido en informe; 12759 registros verificados tras reconciliación; partial_certified=false.
Transición a FAILED/INTERRUPTED_UNVERIFIED inferida del código y resultado exitoso; queda verificar lectura del journal actualizado localmente.
No reanudar horizonte vencido. No modificar ni promover el segmento parcial.
No autoriza recopilación C.8, operaciones ni aprendizaje; H sellada.
Pendientes: lectura posterior de journal e informe, recuperación de una recuperación interrumpida (actualmente fail closed), prueba multibloque completa y coste de reconciliación. No atribuir la causa de interrupción sin evidencia adicional.
