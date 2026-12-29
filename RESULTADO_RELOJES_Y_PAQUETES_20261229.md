# Relojes y paquetes originales — 2026-12-29

Conciliados los cinco SHA256 de entrada y los 168 pares ruta/digest de JSON
del informe revision_relojes_v1.json. De los 168 JSON, 25 contienen campos
temporales reconocidos (203 celdas explícitas, 60 civiles); 143 no contienen
campos reconocidos por el inspector, no se declaran sin datos por ese motivo.

- Máximo mercado conocido: 1797972060000000000 ns (22-dic 20:41 UTC).
- Máximo temporal observado en metadatos: 1797979141000000000 ns
  (22-dic 22:39:01 UTC), corresponde al fin programado del plan v2, no al
  último dato de mercado.
- Bitácora: 19185 filas, 50 ejecuciones, 0 rechazadas por la comprobación
  condicional M1; máximo fin de bucket 03-dic 23:32 UTC. No se certifica
  el valor histórico de CANDLE_TIME.
- Historial y respaldos: máximos explícitos/condicionales inferiores al
  máximo de mercado conocido; no se convierte una fecha local en UTC real.

## Archivos originales recuperados de la biblioteca, sin ejecución local

Se recuperaron las copias previamente adjuntadas de tres ZIP. No se publica
su contenido. La copia de contexto profundo coincide en tamaño con el
diagnóstico local; su SHA256 es 8a4179468c6233deb1c0c4e9838181088021745e74ae616df5858d793e993145.
El fallo anterior era una limitación de nuestro verificador: dos fuentes
semilla carecían de campo session explícito, aunque la ruta identificaba
inequívocamente el piloto. Se corrige sin aceptar identidades contradictorias.

| ZIP | Manifiestos conocidos | Segmentos exactos | Otros miembros |
|---|---:|---:|---:|
| contexto profundo v2 | 2 | 33 | 5 informes con digest previamente observado |
| cuarentena recuperada v1 | 1 | 3 | plan y recibo conciliados |
| cuarentena practice v1 | 1 | 24 | plan y recibo conciliados |

En contexto profundo se ejecutó además capture_source sobre ambos conjuntos
originales extraídos de forma acotada: 233416 filas COMPLETE y 83338 filas
INCOMPLETE (316754 en total), digests, conteos y máximos coinciden exactamente
con las fuentes del inventario. NO son filas nuevas ni datos independientes.
La copia de biblioteca se verificó directamente; no se ha calculado el SHA256
del ZIP que permanece en el equipo local. Los dos recibos auxiliares
coinciden con los hashes exportados por el diagnóstico legado y sus respectivos
planes/manifiestos; el de recuperación sigue INCOMPLETE y NOT_REVALIDATED.

Regresión de 74/74 pruebas locales. Sin operaciones ni modificación de bot.py.
Se mantienen el inventario global sin certificar, las 192 incidencias
formalmente abiertas y la evaluación sellada. Las tres copias ZIP de
biblioteca ya tienen todos sus miembros conocidos o conciliados; no
se identifica un nuevo conjunto de mercado apto para evaluación independiente.

## Prioridad de investigación

El diagnóstico verificado anterior de falsa ruptura MIXTO sigue siendo
36/53, 67.92%, sobre 3167 ventanas. Para una cobertura descriptiva del 5%
en ese mismo universo harían falta 159 candidatas (106 más que las observadas).
El intervalo Wilson bilateral ilustrativo de coincidencia es 54.52%-78.91%;
el de cobertura es 1.28%-2.18%. Estos intervalos asumen independencia
binomial que no se ha establecido; no son confianza confirmatoria.
El contraste histórico de los cinco activos (127/278, 45.68%) tampoco
justifica promoción. La siguiente prioridad es desarrollo de una hipótesis
de mayor cobertura con datos consumidos, sin ajustar la hipótesis congelada
ni abrir la evaluación independiente. Continuar la revisión semántica de
artefactos originales cuando esté disponible; no repetir perfiles de metadatos
que ya están conciliados.
