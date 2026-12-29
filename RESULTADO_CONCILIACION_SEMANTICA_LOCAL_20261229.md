# Conciliación semántica local y auditorías derivadas — 2026-12-29

Estado: LOCAL_SEMANTIC_REPORT_RECONCILED_ONLY. Se conserva evaluación sellada, sin autorización operativa/aprendizaje y sin certificación del límite global.

El informe revision_semantica_temporal_local_v1.json recibido tiene SHA-256 03dbd42e38522f7f1a93e92d91934bad180a196e45288b7fe82ea96aa0ef23ce. Vinculado al SHA-256 del inventario y al de revision_relojes_v1.json, 192 pares ruta/motivo idénticos en el mismo orden, 58 dictámenes con hashes exactos de las observaciones previas. Cinco se corroboraron además contra bytes de los ZIP previamente recuperados; los demás son resultados reportados por el auditor local, no relecturas de archivos originales en el ejecutor remoto.

| Dictamen local | Cantidad |
|---|---:|
| Supervisor terminal reconocido | 44 |
| Informe de fallo mínimo | 12 |
| Plan de cuarentena | 2 |
| Pendiente de revisión semántica | 134 |

La fecha de mercado conocida (22-dic 20:41 UTC) y máxima observación/cota condicional de reloj (22-dic 22:39:01 UTC) permanecen iguales. Se regeneró el guard de separación con el hash del informe local, 261 hashes previos y piso estrictamente posterior a 22-dic 22:40 UTC. Sigue siendo solo un guard de separación conocida, no un plan prospectivo independiente.

## Nueva revisión semántica de informes derivados

Se incorporó un reconocedor estricto de los informes agregados antiguos de piloto aceptado y de interrupción. Valida esquema, identidad, referencia al manifiesto/prefijo inventariado, conteos, canales, actividad y telemetría de duración. No reinterpreta relojes monotónicos como UTC. Los esquemas actuales con campos adicionales no incluidos (por ejemplo startup_diagnostic) quedan pendientes; no se reconocen arbitrariamente. No se copian saldos, precios ni muestras de mercado.

En los ZIP disponibles se verificaron dos informes originales adicionales a los 58 locales:
- f15d: informe agregado aceptado, referencia a 233416 registros ya contabilizados.
- 2ea4: informe agregado de interrupción, referencia a 83338 registros sellados ya contabilizados. Sigue incompleto, no es una captura aprobada.

Total: 60 documentos reportados/verificados (58 locales, 2 nuevos sobre copias recuperadas), 132 pendientes de revisión semántica, 192 incidencias formales originales intactas. De los 132 pendientes quedan 117 artefactos diversos y 15 bloqueos de captura/fecha; 53 de los 117 son informes de piloto potencialmente revisables mediante el nuevo auditor (sin garantía de reconocimiento). No se añadieron registros de mercado ni señales. La evidencia previa mantiene 8618 filas observadas en restos sin igualdad exacta de bytes; no se certifica su integridad.

Para continuar sobre fuentes originales que solo existen en el equipo del usuario, se puede ejecutar la siguiente revisión de solo lectura:
```bash
git pull --ff-only origin bootiq-v3-auditoria && python auditar_informes_piloto_semanticos_v1.py inventario_revision_20261222.json revision_relojes_v1.json revision_semantica_temporal_local_v1.json --root . --output revision_informes_piloto_local_v1.json
```
No conecta al broker. No elimina ni modifica fuentes, no aprende, no opera. Se necesita el resultado para conciliar dictámenes locales adicionales.

165 pruebas focalizadas locales aprobadas (14 nuevas), no CI integral ejecutado en esta copia parcial. No se modifica bot.py, selector, estrategia ni protocolo prospectivo congelado.
c6520c7d249fd8697e887b8d9c4d3215ae72e6bae7e75b31c7e5db180e1c1eb7  resultado_conciliacion_semantica_local_v1.json
34b9c6133cb893854336820537db0fc6ace97b8e6db014fab48083be04d880d6  resultado_separacion_temporal_local_v1.json
17a8373b0e383bdfedf730b15274fad85f881069833c9fe6c4a10aa4b1d8a536  resultado_informes_piloto_semanticos_v1.json
