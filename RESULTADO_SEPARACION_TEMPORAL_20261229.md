# Revisión semántica y separación temporal — 2026-12-29

Estado: QUARANTINE_TEMPORAL_GUARD_PREPARED, sin certificación global ni autorización de operaciones/aprendizaje. Evaluación independiente cerrada. No se modificó bot.py ni el protocolo prospectivo congelado.

## Corrección del reloj

El diagnóstico anterior no reconocía started_ns y ended_ns de supervisor_intravela_v2.py. Se interpreta estrictamente el esquema del productor: intentos consecutivos, epoch ns dentro de un dominio válido, orden de inicio/fin, resultado terminal, códigos de retorno y reintento. No se interpreta start_ns/end_ns de telemetría monotónica como reloj civil. Esquemas desconocidos, ejecución en curso, cambios de hash, rutas no permitidas y propiedades extra no se consideran verificados.

El auditor nuevo coteja los bytes y SHA-256 con los 168 JSON del reporte de relojes vinculado al inventario. En los ZIP recuperados verifica cinco documentos de metadatos con schema explícito y digest exacto (2 supervisores terminales, 1 auditoría de fallo mínima, 2 planes de cuarentena). Los planes comprueban sus conjuntos de hashes previos, frontera anterior, duración, slot y referencias a código; son planes, no nuevas observaciones. No se reclasifica una captura incompleta como válida. Los 187 restantes requieren revisión semántica; las 192 incidencias formales originales permanecen en el inventario, sin edición automática. La herramienta puede examinar los 50 supervisores y auditorías de fallo simples en el equipo donde existen los originales. No exporta contenido bruto ni credenciales.

## Separación

- Límite conocido de mercado: 1797972060000000000 ns (22-dic-2026 20:41 UTC).
- Máximo de relojes explícitos y cotas condicionales observadas: 1797979141000000000 ns (22-dic 22:39:01 UTC).
- Piso de seguridad de metadatos redondeado al minuto siguiente: 1797979200000000000 ns (22-dic 22:40 UTC), excluye igualdad y cualquier intervalo anterior.
- Lista de 261 hashes consumidos/conocidos, enlazada al SHA-256 del inventario y dictamen semántico. Rechaza IDs de manifiesto conocidos, intervalos que cruzan el piso o que no empiezan después de la fecha de preregistro presentada. Estos límites son solo controles de metadatos; no certifican la integridad de la captura ni autenticidad del preregistro. Para eso se requiere preflight original y verificación externa.

No se programa ni se abre evaluación independiente. El piso no equivale a una nueva fecha prospectiva; los archivos con fechas posteriores no son automáticamente independientes. El protocolo original sigue exigiendo inventario certificado, plan futuro y todas sus comprobaciones.

## Evidencia aún inaccesible

No están disponibles los originales de la mayoría de esos documentos ni los restos no sellados que permanecen en el equipo del usuario. El anterior análisis contabilizó 8618 filas observadas de segmentos extra sin coincidencia exacta. No se deben promocionar ni declarar resueltas. Es necesaria la revisión en el equipo de origen; el nuevo script procesa originales explícitamente enumerados y produce un único informe, sin conexión al broker:

```bash
git pull --ff-only origin bootiq-v3-auditoria && python auditar_metadatos_temporales_semanticos_v1.py inventario_revision_20261222.json revision_relojes_v1.json --root . --output revision_semantica_temporal_local_v1.json
```

No es una orden de operación ni una captura. El resultado permitirá ampliar los dictámenes basados en bytes, no concederá por sí mismo una certificación global.

151 pruebas focalizadas aprobadas (21 nuevas). La prueba integral local sigue limitada por la copia parcial y config privada ausente. No se infiere rendimiento de estas pruebas.
89163818fe64ed9bb96c1f9dca849428540a944d42a6ebbd44a2e4cafb9aeebb  resultado_metadatos_semanticos_v1_final.json
5d243ab9771de11529ed01fa18c45f1e35ab2ba37d650c3cd955ef769aa6ba6e  resultado_metadatos_semanticos_v1_compacto.json
bb5bb7d518b63af1802accbe4d9199c71c7954878be0fb55f86b639dd8e06eb3  resultado_separacion_temporal_v1.json
