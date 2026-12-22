# Cobertura cronológica y contexto largo — 2026-12-22

Desarrollo descriptivo; no autoriza órdenes, aprendizaje o cambios de estrategia. Se reutilizaron los tres informes verificados de capturas completas; no se abrió evidencia independiente. Las etiquetas son a normalización +100 ms, no disponibilidad estricta por candidato en recepción ni liquidaciones de broker.

## Método

Se comparan dos resoluciones fijas y ciegas a resultado: (1) veto de todos los candidatos de un minuto con más de un activo elegible y (2) conservar solo el candidato de menor secuencia de entrada. Se deduplican votos del mismo activo/minuto, se exige idéntica secuencia, régimen y etiqueta orientada, y se veta oposición de direcciones en ese activo/minuto. El comparador IMP_REFERENCIA no es setup y se excluye de los conjuntos 24/181 combinados. Las seis familias ya existentes de 181 M1 se comparan completas, sin elegir las mejores. El escenario combinado usa el denominador de 24 M1, por ser ventana corta contenida en la larga (en estas capturas todos los contextos normalizados fueron idénticos). Los bloques se reinician por sesión. Para falsa ruptura MIXTO se aplica el arbitraje antes del régimen, como en el diagnóstico previo. El orden es de observaciones y normalización, no garantía de orden de ejecución real. No se modifica la política de admisión.

## Resultados por sesión y totales

| Escenario | Veto S1 | S2 | S3 | Total veto | Primero S1 | S2 | S3 | Total primero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MECHANISM_UNION_24 | 39/78 | 39/75 | 42/78 | 120/231 (51.95%) | 55/108 | 55/103 | 61/111 | 171/322 (53.11%) |
| ALL_SETUP_24 | 41/80 | 39/75 | 42/80 | 122/235 (51.91%) | 57/111 | 56/104 | 61/113 | 174/328 (53.05%) |
| FALSE_BREAKOUT_MIXTO | 17/28 | 9/12 | 11/15 | 37/55 (67.27%) | 18/31 | 9/14 | 11/16 | 38/61 (62.30%) |
| LONG_181 | 12/22 | 8/17 | 4/11 | 24/50 (48.00%) | 23/54 | 24/49 | 24/54 | 71/157 (45.22%) |
| COMBINED_24_181 | 38/70 | 32/62 | 33/64 | 103/196 (52.55%) | 64/134 | 61/123 | 70/137 | 195/394 (49.49%) |

| Escenario | Cobertura veto | Cobertura primero | PnL hipotético veto 0.75 | PnL primero 0.75 |
|---|---:|---:|---:|---:|
| MECHANISM_UNION_24 | 7.29% | 10.17% | -21.00 | -22.75 |
| ALL_SETUP_24 | 7.42% | 10.36% | -21.50 | -23.50 |
| FALSE_BREAKOUT_MIXTO | 1.74% | 1.93% | 9.75 | 5.50 |
| LONG_181 | 6.52% | 20.47% | -8.00 | -32.75 |
| COMBINED_24_181 | 6.19% | 12.44% | -15.75 | -52.75 |

- La unión de mecanismos 24 gana 91 candidatos, pero solo 51 de esos nuevos candidatos coinciden (56.04%); el resultado total no alcanza 60% y el PnL hipotético empeora.
- Falsa ruptura MIXTO: 37/55 a 38/61, la cobertura mejora solo 0.19 puntos porcentuales y S1 cae a 18/31 (58.06%). Esta comparación no exige la disponibilidad previa estricta, por lo que el 67.27% de referencia no es el 67.92% estricto del análisis posterior.
- El contexto largo 181 M1 no arregla el problema: unión combinada 24/181 con arbitraje cronológico 195/394 (49.49%). No se justifica modificar el selector operativo.
- Ninguno de los escenarios alcanza los criterios fijos de tres sesiones (60%, 20 candidatos, cobertura 5% y todos los bloques completos >=12/20). No promover.

## Inventario pendiente

El archivo local del inventario sigue con 181 revisiones y global_boundary_certified=false. El zip offline disponible contiene únicamente herramientas de inventario, no los archivos originales de las revisiones. Las copias originales de tres capturas verificadas y los archivos históricos disponibles no demuestran el contenido de los demás artefactos, sufijos o manifiestos. No se cierra una revisión por coincidencia del nombre ni se modifica la frontera global.

Desglose: UNPARSED_RESEARCH_ARTIFACT: 167, INCOMPLETE_CAPTURE_UNSEALED_SUFFIX: 9, CAPTURE_UNRESOLVED:ValueError: 3, MISSING_PILOT_MANIFEST: 1, SOURCE_UNRESOLVED:ValueError: 1.

## Reproducción

`python auditar_cobertura_cronologica_v1.py informe_s1.json informe_s2.json informe_s3.json --output cobertura.json`

42/42 pruebas locales (7 nuevas + 35 regresiones).

Siguiente paso de desarrollo: estudiar un mecanismo de confirmación previo a la entrada que mejore precisión sin ampliar artificialmente cobertura, manteniendo la separación entre descubrimiento y confirmación. No iniciar PRACTICE operativa.
