# Estabilidad entre tres capturas completas — 2026-12-22

Estado: desarrollo descriptivo, no confirmatorio. Ninguna regla se promueve, no se modifica bot.py, no se autoriza operación ni aprendizaje.

## Método

Se regeneraron los informes anteriores con los mismos 54 archivos CRLF del código de la última captura; las señales de 24 M1 coincidieron exactamente con las de los informes anteriores. Se reutilizó el informe de la captura completa v2 ya regenerado desde segmentos sellados. Los tres intervalos son disjuntos. Las etiquetas son direccionales a normalización + 100 ms; no son resultados del broker. La disponibilidad al recibir el evento solo se contabiliza globalmente; no se afirma causalidad estricta al recibir por candidato.

Cribado de desarrollo: por sesión al menos 20 minutos únicos, 60% de coincidencias sobre todos los candidatos, cobertura de al menos 5% de ventanas activo/minuto evaluadas, retorno hipotético positivo al payout 0.75 (también se calcula 0.83), y cada bloque completo de 20 al menos 12 coincidencias. Empates/no verificados no se cuentan como acierto. Se excluyen todos los candidatos de minutos simultáneos dentro de cada familia o cohorte. Los bloques se reinician por sesión. Cohortes preexistentes de confluencia, no nuevos filtros adaptados a resultados. El 5% es un criterio de cobertura de investigación, no una regla operativa.

## Fuentes

- S1: `pilot_f15d0cc15b414e229917e3169e9c69d6`; manifest `f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c`; ventanas 1046, idénticas en recepción 1021; intervalo ns [1797636684000000000, 1797651084203236213].
- S2: `pilot_cc024bbb62914649bc163477aea1eb34`; manifest `3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4`; ventanas 1046, idénticas en recepción 1039; intervalo ns [1797726268000000000, 1797740668090639972].
- S3: `pilot_b5b7ea38c65e4a5991f9e08be687f7f0`; manifest `80b7100a9ed9a76e20c1e2c9094f0c801079580a3a0f7a505782a92c64d70a2a`; ventanas 1075, idénticas en recepción 1031; intervalo ns [1797957608654831450, 1797972008374896319].

SHA256 de informes en orden de lectura:
- `5f83f873b2f85142ee4a97e241bf624789f7ad40d709f07b6e6d3e1262f6a271`
- `96bf1e35fe45a8241f385c082ce74169639fc1d894795784e014860c37d5d304`
- `a2bd0299f8143ece80bd13c94870348a6c73c27748fb97e6909fed1c640c7e74`

## Resultados (aciertos/candidatos únicos)

| Familia/cohorte | S1 | S2 | S3 | Total | Cribado |
|---|---:|---:|---:|---:|---|
| BASE | 7/15 | 14/24 | 18/31 | 39/70 | No |
| GEO_BASE_UBICACION | 6/13 | 9/18 | 12/19 | 27/50 | No |
| GEO_RECHAZO_NIVEL | 12/20 | 9/19 | 8/22 | 29/61 | No |
| GEO_FALSA_RUPTURA_2 | 28/52 | 20/35 | 27/39 | 75/126 | No |
| GEO_RECHAZO_TESTADO | 1/3 | 2/6 | 2/5 | 5/14 | No |
| GEO_RECHAZO_APROXIMACION | 10/17 | 10/17 | 6/17 | 26/51 | No |
| GEO_FALSA_RUPTURA_TESTADA | 7/11 | 5/14 | 8/14 | 20/39 | No |
| GEO_FALSA_RUPTURA_CONFIRMACION | 11/25 | 8/15 | 12/19 | 31/59 | No |
| MOV_AGOTAMIENTO | 8/19 | 5/14 | 9/15 | 22/48 | No |
| MOV_AGOTAMIENTO_ZONA | 6/12 | 4/11 | 4/8 | 14/31 | No |
| VOL_RECHAZO_CONTRACCION | 6/10 | 4/10 | 4/13 | 14/33 | No |
| VOL_RECHAZO_EXPANSION | 6/12 | 7/11 | 4/9 | 17/32 | No |
| MOV_COMPRESION_RUPTURA | 20/42 | 24/44 | 21/39 | 65/125 | No |
| MOV_COMPRESION_ALINEADA | 11/19 | 17/26 | 13/24 | 41/69 | No |
| VOL_COMPRESION_ESPACIO | 0/2 | 2/3 | 5/8 | 7/13 | No |
| VOL_COMPRESION_EXTREMO | 8/13 | 11/19 | 8/14 | 27/46 | No |
| GEO_PULLBACK_TENDENCIA | 0/0 | 0/0 | 0/0 | 0/0 | No |
| IMP_RETROCESO_CONFIRMADO | 2/3 | 0/2 | 1/2 | 3/7 | No |
| IMP_RETROCESO_SOMERO | 2/3 | 0/2 | 1/1 | 3/6 | No |
| IMP_RETROCESO_PROFUNDO | 0/0 | 0/0 | 0/1 | 0/1 | No |
| IMP_REFERENCIA | 46/74 | 12/33 | 23/47 | 81/154 | No |
| RUPTURA_RETEST | 3/4 | 1/2 | 0/3 | 4/9 | No |
| CONTINUACION_TENDENCIA | 0/0 | 0/0 | 0/0 | 0/0 | No |
| UNANIMOUS_UNION | 39/78 | 39/75 | 42/78 | 120/231 | No |
| ONE_GROUP | 38/77 | 37/73 | 42/79 | 117/229 | No |
| MULTIPLE_GROUPS | 1/1 | 2/2 | 1/2 | 4/5 | No |
| MULTIPLE_RAW_VOTES | 34/63 | 34/62 | 34/66 | 102/191 | No |
| RAW_MULTIPLE_ONE_GROUP | 33/62 | 32/60 | 34/65 | 99/187 | No |

## Interpretación

- 0/23 detectores y 0/5 cohortes pasan todos los criterios. GEO_FALSA_RUPTURA_2 suma 75/126 (59.52%); por sesión 53.85%, 57.14% y 69.23%; bloques completos 10/20, 11/20; 13/20; 14/20. PnL hipotético a 0.75: -3, 0, +8.25 unidades. No es constante.
- UNANIMOUS_UNION 120/231 (51.95%), nueve bloques completos de 20: 11,9,10; 12,11,8; 7,15,10 aciertos. PnL hipotético a 0.75: -9.75, -6.75 y -4.5.
- MULTIPLE_RAW_VOTES 102/191 (53.40%): multiplicidad de detecciones no implica confirmación independiente.
- IMP_REFERENCIA 81/154 (52.60%): 46/74, 12/33, 23/47; es comparador descriptivo, no candidata.
- Tres sesiones y 3167 ventanas evaluadas no constituyen una validación independiente de las reglas. El total de candidatos no es un total de operaciones únicas entre familias.
- El resultado anterior de la combinación contraria/impulso (33/43 en desarrollo) no se sostuvo en la captura completa v2 (10/26). Se conserva el hallazgo de desarrollo, no se reetiqueta como rentabilidad ni se usa para promover.

## Reproducción y pruebas

`python -m unittest tests.test_auditar_estabilidad_tres_sesiones_v1 -v` (7/7 local, sin credenciales).

`python auditar_estabilidad_tres_sesiones_v1.py informe_s1.json informe_s2.json informe_s3.json --output estabilidad_tres.json`

Los informes deben regenerarse desde los segmentos sellados con los detectores completos; la herramienta valida el contenido estructural, no certifica su procedencia. No se suben capturas ni precios. Próximo paso: estudiar por qué las falsas rupturas tienen distinta distribución contextual entre sesiones y separar la geometría de la ejecución temporal, sin ajustar sobre la tercera captura como si fuera independiente.
