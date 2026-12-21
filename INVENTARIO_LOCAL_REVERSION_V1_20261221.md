# Inventario local de fuentes para reversión prospectiva (21-12-2026)

Herramienta offline de solo lectura: inventariar_fuentes_reversion_v1.py.
Resuelve el inventario pendiente de RECOLECCION_PROGRAMADA_REVERSION_V1_1_20261221.md
sin pedir credenciales, precios, historial completo ni archivos privados.
No conecta a IQ Option, no calcula señales ni habilita operaciones.

## Alcance y política

- Recorre carpetas de investigación bajo la raíz de BootIQ con prefijos
  data_, capturas_, experimentos_, reportes_, historical-, bootiq-,
  y archivos raíz con prefijos de fuentes de trading conocidas.
  Omite carpetas ocultas, enlaces simbólicos y puntos de reanálisis
  (incluidas junctions de Windows). No inspecciona config.py, .env,
  credenciales, carpetas ajenas ni datos de otros proyectos.
- Verifica manifiestos de capturas pilot_* y segmentos sellados,
  hash, conteo y máximos de recibo/evento/cierre de vela. Un prefijo
  incompleto se conserva, pero se marca explícitamente como pendiente:
  el sufijo no sellado puede contener datos adicionales.
- CSV: solo campos reconocidos de tiempo para la frontera; admite
  segundos, ms, us y ns de epoch inequívocos, o ISO con zona explícita
  (ISO ingenuo solo si columna explícitamente UTC). Rechaza fechas
  ambiguas, filas sin tiempos y cambios de fichero durante lectura.
  CSV de velas sin cierre explícito: reserva conservadora de 24 h
  desde el último tiempo para no infravalorar la frontera de datos
  consumidos; no es duración atribuida a la vela. Un hash del
  inventario previo exacto conserva su frontera verificada.
- Deduplica por SHA256. Conserva seis fuentes semilla ya verificadas
  incluso si no están en el PC, distingue copia local de nueva fuente.
  Compara conteos y límites de capturas duplicadas.
- ZIP, JSON/JSONL no reconocidos, bases de datos, respaldos y otros
  formatos aparecen como pendientes de revisión; no se descomprimen
  ni se ignoran silenciosamente. Un informe derivado puede ser
  redundante, pero debe identificarse antes de cerrar el inventario.
- Salida JSON de metadatos: nombres relativos, hashes, conteos,
  máximos temporales y lista de pendientes; no incluye filas, precios,
  secretos ni rutas absolutas. No modifica datos fuente.
  Es un inventario parcial, nunca certifica por sí solo que no existan
  otras fuentes en otras carpetas, máquinas o respaldos. Siempre
  global_boundary_certified=false; revisión posterior obligatoria.

## Prueba real offline

Se montó una raíz temporal con copias por enlace duro de las tres
capturas ya verificadas y tres CSV históricos, sin modificar sus datos.
El escáner volvió a leer las seis fuentes, 492564 registros totales
(481564 registros crudos y 11000 velas), reconoció las seis como
duplicadas de la semilla, no creó fuentes adicionales y no registró
pendientes en esa raíz de prueba:

- local_sources_read: 6
- duplicate_copies: 6
- needs_review_count: 0
- max_timestamp_ns: 1797789060000000000 (2026-12-20 17:51 UTC)
- global_boundary_certified: false

La ausencia de pendientes en esta raíz no acredita la cobertura
global del PC. 253 pruebas focalizadas offline (7 nuevas), todas
aprobadas con configuración mínima simulada. Se probó época,
zonas horarias, límites de velas, privacidad, duplicados, formatos
desconocidos, enlaces y capturas completas/incompletas. No suite
completa ni conexión al broker.

## Única acción local requerida para avanzar

En Git Bash, dentro de ~/bootIQ y con el venv activo:

    git pull --ff-only origin bootiq-v3-auditoria && python inventariar_fuentes_reversion_v1.py --output inventario_reversion_local.json

Compartir solamente inventario_reversion_local.json (no el resto de
fuentes ni config.py). Si el fichero existe, usar otro nombre de salida;
no se sobreescriben informes. Revisar pendientes y fuentes fuera del
alcance antes de cerrar la frontera. No crear/registrar ni ejecutar
un plan prospectivo con esta salida sin completar esa revisión.
