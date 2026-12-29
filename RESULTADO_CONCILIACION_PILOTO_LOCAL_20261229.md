# Conciliación de informes piloto locales — 2026-12-29

Estado: LOCAL_PILOT_REPORT_RECONCILED_ONLY. Sin autorización operativa ni aprendizaje. Evaluación independiente sellada y frontera global no certificada.

Informe recibido revision_informes_piloto_local_v1.json, SHA-256 40b00a8af2b0c50d8c5aacb27d214d63185c00f580710130dfad02bf8bacdd66. Conciliado contra los cuatro hashes de entrada, los 55 caminos esperados, los hashes originales observados y las referencias a manifiestos por identidad, tipo y conteo. Se verificaron los totales del informe y la coincidencia exacta de los dos dictámenes auditados antes a partir de los ZIP disponibles.

- 35 informes agregados de piloto aceptado y 4 interrupciones reconocidos por el auditor local.
- 16 esquemas/estados pendientes: 6 esquemas de auditoría aceptada desconocidos, 4 estados de auditoría aceptada no reconocidos, 6 estados de interrupción no reconocidos.
- Total acumulado **97** metadatos reportados/verificados (58 anteriores + 39 nuevos, no se añaden de nuevo los 2 del ZIP). Siete dictámenes corroborados con originales recuperados, los demás reportados por el ejecutor local.
- 95 pendientes semánticos: 80 artefactos diversos y 15 bloqueos de captura/fecha. Las 192 incidencias formales permanecen intactas: no es una certificación de integridad de captura.
- Cero registros nuevos acreditados; ninguna medida de rentabilidad cambia.

El siguiente paso es un único censo conjunto actualizado, no nuevos comandos para cada tipo documental. El inventario original es del 22-dic y el alcance de datos más reciente del equipo del usuario es necesario. El nuevo script conserva el seed de 261 hashes, compara nuevas fuentes y cambios de rutas, vuelve a comprobar las cinco observaciones de segmentos extra y genera perfiles de esquema redaccionados para los JSON todavía pendientes. No exporta precios, saldos, muestras de operaciones ni credenciales. No convierte una ausencia en resolución, ni promueve datos no sellados. Si aparecen nuevos datos, se contabilizan como conocidos, no como evidencia independiente. Los perfiles de esquema no equivalen a verificación semántica.

Ejecución local única, solo lectura:
```bash
git pull --ff-only origin bootiq-v3-auditoria && python revisar_censo_pendiente_v1.py inventario_revision_20261222.json revision_relojes_v1.json revision_semantica_temporal_local_v1.json revision_informes_piloto_local_v1.json revision_bloqueos_v1.json revision_restos_v1.json --root . --output censo_pendiente_local_v1.json
```

Se mantiene el límite anterior conocido hasta obtener la revisión actual. Persisten además 8618 filas observadas extra sin igualdad exacta a bytes sellados, según el informe previo; la comprobación de las colas no las rehabilita.

178 pruebas focalizadas locales aprobadas (13 nuevas), más una prueba de cableado del censo con datos de reportes anteriores inyectados; esta no es una nueva inspección local. No se ejecutó el censo real en la copia parcial remota (originales ausentes). CI integral no ejecutado localmente. Sin modificar estrategia, bot.py o protocolo prospectivo congelado.
4d3e42743b4f1b1611c72bbecac6e474fffdfff26e3b9d9a4a1f3ce2db875919  resultado_conciliacion_piloto_local_v1.json
