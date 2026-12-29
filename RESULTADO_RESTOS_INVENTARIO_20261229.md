# Restos de inventario — 2026-12-29

Conciliación del informe local revision_restos_v1.json con los dos informes
de origen por SHA256 y conjuntos exactos de incidencias. Sin leer muestras
de mercado ni etiquetas en el ejecutor remoto.

- Cinco segmentos observados: 21236 filas, 0 filas rechazadas por el inspector.
  No son filas verificadas por un manifiesto adicional ni nuevas señales.
- Máximo observado: 1797359580000000000 ns (2026-12-15 18:33 UTC).
  Es inferior al máximo conocido del inventario: 1797972060000000000 ns
  (2026-12-22 20:41 UTC), todavía no certificado globalmente.
- 41 JSON adicionales, todos analizados: 7 tienen referencias de sesión y
  manifiesto conocidas; 5 solo hashes; 29 ninguna referencia conocida.
  Son referencias sin asociación semántica certificada.
- 168 JSON analizados entre los dos informes, 168 hashes distintos.
- La captura huérfana pilot_dd89db8d7c3b498ab75244656a77d236 refiere por
  archive.json a un manifiesto conocido de la misma sesión y coincide en
  cantidad observada (4444) y máximo timestamp. Es una candidata a copia
  archivada; todavía no se ha probado igualdad de bytes descomprimidos.

Se añade revisar_formatos_legado_v1.py: compara SHA256 del contenido
descomprimido de los cinco segmentos con entradas de manifiestos conocidos;
revisa cuatro ZIP por archivo/miembro, sin extraer y con límites de tamaño;
distingue bytes previamente verificados de bytes previamente observados;
perfila fechas explícitas en backups y registros de sombra, sin inferir zona
horaria ni exportar contenidos. Formatos no reconocidos, archivos modificados
y observaciones sin semántica comprobada conservan REVIEW_REQUIRED.

Pruebas locales: 58/58 en siete módulos, incluidas fixtures sintéticas de
archivos comprimidos, manifiestos alterados, miembros faltantes, ZIP con
rutas no permitidas y timestamps ambiguos. No son pruebas de rentabilidad.

Siguiente ejecución local:
`python revisar_formatos_legado_v1.py inventario_revision_20261222.json revision_bloqueos_v1.json revision_restos_v1.json revision_metadatos_v1.json --root . --output revision_legado_v1.json`

No se cierran las 192 incidencias automáticamente; no se autoriza
aprendizaje ni órdenes, no se cambia bot.py ni el protocolo prospectivo.
