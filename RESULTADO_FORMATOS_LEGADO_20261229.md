# Conciliación de formatos legado y cobertura de bytes — 2026-12-29

Se comprobó la vinculación de los cuatro informes anteriores con el diagnóstico
legado, sus conjuntos de rutas y referencias SHA256 conocidas. El informe local
confirma dos coincidencias exactas de contenido descomprimido:

- 8174 filas de segment_000006.jsonl.part corresponden al segmento sellado
  comprimido de la misma sesión.
- 4444 filas de la copia archivada corresponden al segmento de la sesión
  pilot_dd89db8d7c3b498ab75244656a77d236. Se había considerado huérfana por
  ausencia de manifiesto local; no es una nueva fuente de filas.

De las 21236 filas adicionales observadas, 12618 son duplicadas y 8618 no tienen
una coincidencia exacta reportada. No se incorporan como nuevas fuentes
verificadas ni se cuentan dos veces. Las copias ZIP de cuarentena v1 y v2
contienen 3 y 24 segmentos de bytes conocidos, respectivamente, sin segmento
esperado ausente o alterado; cada una tiene un miembro auxiliar desconocido.
El ZIP de contexto profundo sigue sin resolverse.

Cobertura de bytes visibles (no integridad de captura completa):
- 9 prefijos sin archivos extra, incluido un prefijo vacío.
- 1 prefijo con copia redundante exacta.
- 1 copia huérfana con bytes de segmento conocidos.
- 3 capturas con restos no sellados sin coincidencia exacta.
- 1 historial con fecha ambigua.

Son 11 de las 14 capturas objetivo con bytes de mercado visibles contabilizados
según los informes locales; las 192 incidencias globales siguen explícitas.
No se concede elegibilidad a capturas incompletas y no se certifica la
independencia.

El registro de sombra de 19185 filas no tenía timestamps reconocidos por el
primer inspector. Se revisó el productor de la rama: trazabilidad_rondas_sombra.py
registra run_id y vela_ronda; bot.py inicializa run_id con time.time_ns() y
calcula vela_ronda con epoch seconds // CANDLE_TIME. El nuevo auditor interpreta
run_id según ese esquema y calcula un límite de vela M1 solo condicional a
CANDLE_TIME=60; no presume configuración histórica. Los historiales de 386,
431 y 580 filas tienen fechas locales sin zona; no se suman como filas únicas.
Se observan límites civiles condicionales (+24h bajo supuesto explícito de
offset civil absoluto <=24h), no se atribuye zona ni se usa ese límite para
certificación automática. También se revisan campos temporales explícitos en
los 168 JSON con hashes previamente recibidos y el motivo del ZIP no resuelto.

Pruebas locales: 67/67 en nueve módulos, sin conexión al broker ni cambios en
bot.py, estrategia, criterios congelados o aprendizaje. Las pruebas sintéticas
no son evidencia de rendimiento.

Siguiente diagnóstico local:
`python auditar_relojes_legado_v1.py inventario_revision_20261222.json revision_bloqueos_v1.json revision_restos_v1.json revision_metadatos_v1.json revision_legado_v1.json --root . --output revision_relojes_v1.json`
