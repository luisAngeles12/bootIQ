# Conciliación de metadatos del inventario — 2026-12-29

Estado: diagnóstico de referencias, no evidencia independiente. Sin órdenes,
aprendizaje ni modificación de la estrategia.

Se cruzó el inventario local de 261 fuentes con el reporte de 192 incidencias
generado por revisar_inventario_pendiente_v1.py. Las 192 rutas y motivos
coinciden con el inventario; los 127 JSON interpretados tienen 127 digests
distintos.

| Resultado | Archivos |
|---|---:|
| Sesiones y hashes de manifiestos coherentes con el inventario | 52 |
| Referencia de sesión sin hash conocido | 20 |
| Sin referencia interna conocida | 55 |
| No inspeccionados | 65 |
| Total | 192 |

Los 52 informes (42 auditorías, 9 registros de progreso, 1 supervisor)
referencian 42 sesiones y 42 hashes de manifiestos distintos. No se
detectaron conflictos en las referencias exportadas. Esto no comprueba la
asociación semántica por campo, integridad original, cobertura, ni
independencia de las fuentes. No se cierra ninguna incidencia por coincidencia
de ruta o referencia. El máximo temporal conocido permanece
1797972060000000000 ns sin certificar.

Los 65 no inspeccionados incluyen 50 artefactos de otros tipos y 15
incidencias de captura o timestamp (10 sufijos sin sellar, 3 capturas sin
registros sellados, 1 manifiesto ausente, 1 CSV con zona horaria no resuelta).

Pruebas locales: 17/17, incluidas 9 nuevas para reconciliación y conservación
de bloqueos. Reproducción:
`python -m unittest test_revisar_inventario_pendiente_v1 test_reconciliar_metadatos_inventario_v1 -v`

No se publican los datos ni los informes originales. No se ejecuta evaluación
de 80 señales; se requiere revisar fuentes locales originales.
