# Contraste de desarrollo intravela — 20 diciembre 2026

Captura recibida del operador y analizada offline. DEVELOPMENT_ONLY, COMPLETE; authorizes_trades=false, authorizes_learning=false, evaluation_sealed=true. No órdenes, pagos, fills ni aprendizaje. No reservar como evaluación independiente.

- Session: `pilot_cc024bbb62914649bc163477aea1eb34`.
- Manifest SHA256: `3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4`.
- ZIP SHA256: `ab4c53e98439dd6a6fb2406a7038a8d5cb7fb92285f1c667b55e972daf9d6cc2`.
- 24 segmentos, 233533 registros, 219258 mercado, 14275 timeSync; ZIP CRC, almacenamiento y hashes verificados. Recepción UTC 2026-12-20 00:25:01.422868 a 04:24:27.964216; último evento de mercado candidato 1797740668090639972 ns. No certifica frontera global de todas las fuentes.
- 1190 minutos completos, 1046 ventanas 24+1, 245 ventanas 181+1. Contexto a recepción 1039/1046 y 244/245; a normalización 1046/1046 y 245/245.
- 39 intervalos de recepción >1 s, 3 >5 s, máximo 37.6267941 s. Sin regresiones de recepción. Procesamiento completo: media 2.0014 ms, P95 7.7741 ms, P99 17.0569 ms, máximo 746.4503 ms; 0 >1 s.
- Diagnóstico temporal: 233353 registros marcados, 180 sin alerta; RELATIVE_OFFSET 233328, GLOBAL_GAP 3, STREAM_GAP 6. Las 41 ocurrencias BASE/mecha (38 secuencias únicas) marcadas en todas las ventanas 5/10/15/30/60/120 s. Diferencia reloj local menos evento inicialmente ~129.18 s en los 5 activos y finalmente ~-0.10 a -0.15 s; desplazamiento relativo final ~-129.3 s. No atribuir causalidad ni interpretar como latencia absoluta. No borrar las alertas ni recalibrar a posteriori.

## Comparación reproducible

Se reutilizan los comparadores versionados, con ventanas de 24 y 181 barras y presupuestos 0/5/20/100 ms; los cuatro presupuestos coinciden en conteos. Los resultados son coincidencias direccionales observadas, no operaciones. Planos excluidos solo del denominador binario, conservados en conteos.

| Contexto | Detector | Candidatos | Coincidencias | Discordancias | Planos | No verificados | % binario |
|---:|---|---:|---:|---:|---:|---:|---:|
| 24 | BASE | 28 | 16 | 12 | 0 | 0 | 57.14% |
| 24 | RUPTURA_RETEST | 2 | 1 | 1 | 0 | 0 | 50.00% |
| 24 | CONTINUACION_TENDENCIA | 0 | 0 | 0 | 0 | 0 | N/A |
| 181 | BASE | 7 | 5 | 2 | 0 | 0 | 71.43% |
| 181 | CHOCH_BASE | 37 | 21 | 16 | 0 | 0 | 56.76% |
| 181 | CHOCH_ESTRUCTURAL_V1 | 9 | 5 | 4 | 0 | 0 | 55.56% |
| 181 | EMA_BASE | 56 | 26 | 29 | 1 | 0 | 47.27% |
| 181 | EMA_ESTRUCTURAL_V1 | 0 | 0 | 0 | 0 | 0 | N/A |
| 181 | EMA_ESTRUCTURAL_V2 | 0 | 0 | 0 | 0 | 0 | N/A |
| 24 | MECHA_V1 | 10 | 4 | 6 | 0 | 0 | 40.00% |
| 24 | MECHA_V2 | 0 | 0 | 0 | 0 | 0 | N/A |
| 24 | MECHA_V3 | 3 | 1 | 2 | 0 | 0 | 33.33% |
| 24 | MECHA_V4 | 0 | 0 | 0 | 0 | 0 | N/A |

## Agregado de dos sesiones completas sin concatenarlas

Plan explícito con la sesión anterior `pilot_f15d0cc15b414e229917e3169e9c69d6` (hash f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c) y la actual. Comparador batch ejecutado; ventanas 24: 2092; ventanas 181: 477. 3 fechas UTC elegibles para 24 y 2 para 181, pero únicamente dos sesiones de cuatro horas, no tres días de cobertura exhaustiva. No sumar detectores solapados.

| Contexto | Detector | Candidatos | Coincidencias | Discordancias | Planos | No verificados | % binario |
|---:|---|---:|---:|---:|---:|---:|---:|
| 24 | BASE | 45 | 24 | 20 | 1 | 0 | 54.55% |
| 24 | RUPTURA_RETEST | 6 | 4 | 2 | 0 | 0 | 66.67% |
| 24 | CONTINUACION_TENDENCIA | 0 | 0 | 0 | 0 | 0 | N/A |
| 181 | BASE | 9 | 6 | 3 | 0 | 0 | 66.67% |
| 181 | CHOCH_BASE | 73 | 33 | 39 | 1 | 0 | 45.83% |
| 181 | CHOCH_ESTRUCTURAL_V1 | 14 | 5 | 9 | 0 | 0 | 35.71% |
| 181 | EMA_BASE | 115 | 59 | 55 | 1 | 0 | 51.75% |
| 181 | EMA_ESTRUCTURAL_V1 | 1 | 0 | 1 | 0 | 0 | 0.00% |
| 181 | EMA_ESTRUCTURAL_V2 | 1 | 0 | 1 | 0 | 0 | 0.00% |

## Disposición

RUPTURA_RETEST y BASE de contexto 181 alcanzan 66.67% descriptivo con solo 6 y 9 resultados, respectivamente. No cumplen tamaño, calidad o independencia. EMA BASE 59/114 = 51.75%; no mejora sostenida. No promocionar variantes ni alterar umbrales, vetos, selección, producción, C8 o aprendizaje. El diagnóstico de arranque requiere caracterización prospectiva y criterios congelados antes de decidir una nueva admisión; no cambiar la clasificación histórica por los resultados observados.

Pruebas focalizadas de cobertura, batch y replay: 40/40 con código original. No se ejecutó la suite íntegra del repositorio.

El estudio de mechas se ejecutó con el replay original y su variante acelerada. La comparación íntegra resulta idéntica byte por byte; SHA256 de ambos JSON: 32308594b99b2aed9be66ba27afc85fda5e4080976925b0cefdf758e0852b7da. Tiempo de ejecución observado: original 536.455 s, acelerado 30.822 s (~17.4x); no garantía de rendimiento en otros equipos. Se comparte el mismo PrefixContext del comparador previo, manteniendo el fallback original. 42/42 pruebas focalizadas aprobadas, incluyendo dos nuevas de paridad y fallback. El comparador de familias y el batch inicial se ejecutaron con el código versionado sin cambios.

### Descripción del arranque (sin reajuste de etiquetas)

Medianas de la diferencia reloj local menos evento, agrupadas por minuto transcurrido: minuto 1, alrededor de 126–127 s en los activos; minuto 3, 71–72 s; minuto 5, 28.7–29.3 s; minuto 7, 0.45–0.50 s; minuto 29, 0.36–0.39 s; minuto 59, 0.02–0.034 s; minuto 239, alrededor de -0.12 s. Es una diferencia de relojes/observaciones, no una medición de latencia de red. El diagnóstico actual ancla al primer registro y conserva sus alertas. No se usó esta descripción para filtrar candidatos ni para autorizar una nueva sesión.
