# Cierre experimental C.6.5 — Intravela V2

## Alcance
PRACTICE only. Development-only availability and instrumentation pilot.
No predictive candidate, no trading or learning authorization, no independent evaluation access.
Code reference d14b496bc71e139ebe80242186ed54f7960d79a1.
Local intravela tests 131/131; four remote workflows reported successful.
Evidence from operator-provided console reports, not repository-hosted datasets.

## Compared captures
| Metric | First | Second |
|---|---:|---:|
| Session | pilot_dd89db8d7c3b498ab75244656a77d236 | pilot_232f8b56715d4fa6b475d4ecff0b9529 |
| Manifest SHA256 | 9596990ce41dd1538858430a99a46b354979fd4e34a7009071c3fcdd2a97b9d9 | 6d32614702ac406a284dc95675a5f5f162e0af832948dc07f7ee8fc842b6b35d |
| Records | 4444 | 4792 |
| Receipt span s | 299.187 | 299.765 |
| Global gaps >1s | 31 | 5 |
| Global gaps >5s | 14 | 0 |
| Global gaps >10s | 4 | 0 |
| Maximum stored receipt gap s | 17.562 | 4.125 |
| Maximum relative offset s | 48.356480363 | 9.759785095 |
| Balance | final unverified | 8398.5 initial and final |

Second pilot: PILOT_ACCEPTED, 4497 market messages, 295 timeSync, all five assets and six sizes; 4797 accepted, 5 ignored, 4792 written, queue highwater 8/4096. Zero unresolved timestamps, bounded-cache duplicates or out-of-order flags. CPU equivalent to 3.34% of one core. Maximum handler 1.5024ms, queue wait 32ms, writer append 8.3226ms, monitor scheduling excess 32.1752ms. Maximum callback gap 4.1153116s, distinct from stored receipt metric.
TimeSync individual gap 5.078s recovered. Final absolute relative offsets under 0.110s in all six channels. These are relative to separate initial references, not absolute latency.

First archive GZIP level 6 verified: 5941653 -> 442517 bytes (92.552291% reduction); original retained. No integrated compressed capture yet.

## Disposition
C.6.3.5 descriptive comparison complete; C.6.4 balance verified in second session only.
C.6.5 availability pilot accepted with residual timing risks. First pilot remains unaccepted; both remain diagnostic-only, excluded from future independent evaluation.
No causal attribution: sessions differ in time and connection conditions. No demonstrated remediation of upstream delays, no proof of tick completeness or current price freshness, no predictive edge.
Do not change production bot, thresholds, market blocks or execution protocol based on these observations.

## Before prolonged collection (C.7)
1. Implement and test integrated compressed segment storage with full readback verification, bounded memory, crash/incomplete handling and compatible readers. Keep pilot originals.
2. Freeze session boundaries, clock semantics/uncertainty, gap handling, quality annotations, retry/reconnect limits, failure report persistence, and disk/CPU limits before collection.
3. Require separate bounded PRACTICE soak test including segment rotation and verified balance; document failures, no silent filling of gaps or joining disconnected sessions.
4. Audit all consumed data timestamps and freeze new development partition after the latest consumed data, including these pilots. Second last receipt 1796834352663234200 ns is a known receipt boundary, not a complete audit of all sources or event timestamps.
5. Reserve later independent evaluation under PROTOCOLO_VALIDACION_INDEPENDIENTE.md; no outcome-driven changes after freeze.

C.8 prolonged collection NOT authorized by this document. No changes to production operation.


## Anexo — Captura aislada de contexto profundo, 2026-12-18/19

Evidencia de consola aportada por el operador en Windows, no segmentos crudos alojados en GitHub. No modifica el cierre anterior ni autoriza C8.

- Captura PRACTICE independiente: `pilot_f15d0cc15b414e229917e3169e9c69d6`, 14400 s, un intento ACCEPTED.
- Manifest SHA256: `f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c`.
- 233416 registros (219212 de mercado, 14204 timeSync), 24 segmentos, 30550197 bytes comprimidos. Balance inicial/final 8398.5.
- Última recepción informada: 1797651086933688700 ns. Es una frontera conocida de esta sesión, no el máximo certificado de todas las fuentes consumidas.
- 143 intervalos globales almacenados >1 s, 4 >5 s, máximo 12.484 s; las cuatro pausas suman 30.858 s, con los seis canales observados acotados por registros anteriores y posteriores. Offset relativo máximo ~38.7 s, no latencia absoluta ni atribución causal de origen.
- 225157 registros sin alerta diagnóstica y 8259 marcados; sin resolución de timestamps pendiente ni regresiones de reloj local reportadas.
- 233416/233416 registros instrumentados: recepción a normalización media 3.341 ms, P95 10.5542 ms, P99 30.4575 ms; 6 casos >1000 ms.
- Reconstrucción retrospectiva estricta: 1190 minutos completos, 1046 ventanas contiguas 24+1; cuatro activos con 239 minutos cada uno, AUDUSD con 234.
- Replay causal diagnóstico: 1021 contextos idénticos al recibir y 25 incompletos; 1046 idénticos al normalizar. BASE 17 candidatos (8 call, 9 put), MECHA V1 11 (6 call, 5 put), MECHA V2 0. Los 28 candidatos corresponden a 28 secuencias únicas. Sin evaluación independiente ni resultados de órdenes.
- Referencias posteriores observadas en los 28 candidatos para los cuatro presupuestos 0/5/20/100 ms; 27/28 difieren del valor inicial incluso a 0 ms. No certifican precio ejecutable, settlement o latencia.

### Regresión de anotación temporal

Commits `9744bd7` (conteo de minutos) y `96bf9da` (anotación de calidad temporal en replay). El operador confirmó 3/3 y 11/11 pruebas focalizadas respectivamente; 26/26 pruebas relacionadas aprobadas en entorno de desarrollo antes del segundo commit. La reproducción posterior conserva los 1046 contextos y 28 candidatos, y coincide con el cruce manual:

| Ventana de recepción | Sin alerta | Con alerta | BASE sin alerta | MECHA V1 sin alerta |
|---:|---:|---:|---:|---:|
| 5 s | 28 | 0 | 17 | 11 |
| 10 s | 27 | 1 | 17 | 10 |
| 15 s | 25 | 3 | 16 | 9 |
| 30 s | 22 | 6 | 15 | 7 |
| 60 s | 19 | 9 | 13 | 6 |
| 120 s | 16 | 12 | 12 | 4 |

### Disposición

Cierre de este diagnóstico aislado, no certificación de cobertura C8, frescura absoluta ni rentabilidad. Conservar la sesión íntegra exclusivamente como evidencia de desarrollo ya consumida; excluirla de evaluación independiente. No elegir filtros por esta muestra ni promover detectores. No autoriza operaciones, aprendizaje, captura prolongada C8 ni apertura de H. Mantener los vetos SUCIO/CAOTICO y producción intactos. Próximo trabajo: revisión de requisitos para captura de desarrollo prospectiva, auditoría de la frontera de todas las fuentes consumidas y admisión explícita de cualquier horizonte futuro según el protocolo independiente; no repetir este replay salvo regresión de código o verificación de integridad.


## Anexo — Comparación direccional de cinco variantes con segmentos originales

Ejecución directa en entorno de desarrollo (2026-12-19, AST), sin solicitar al operador otra ejecución. Código del commit `7299c4e8aff3f621adb49401264a618095f0cc4a`; misma sesión conocida `pilot_f15d0cc15b414e229917e3169e9c69d6`, manifest SHA256 indicado arriba. Se verificaron los segmentos y se ejecutó el replay completo con `--development-study` y `--extended-mecha-family`. Duración 8m06s. Sin modificar los detectores.

Cobertura: 1046 ventanas evaluadas, 1021 idénticas a recepción, 25 incompletas a recepción, 1046 idénticas a normalización. Regímenes: RANGO 620, MIXTO 386, TENDENCIA_ALCISTA 23, TENDENCIA_BAJISTA 17. 34 ocurrencias de candidatos, 28 secuencias únicas. Resultados idénticos para los presupuestos 0/5/20/100 ms:

| Detector | Candidatos | Coincidencia direccional | Discordancia | Plano | No verificado | Coincidencia sobre binarios |
|---|---:|---:|---:|---:|---:|---:|
| BASE | 17 | 8 | 8 | 1 | 0 | 50.00% |
| MECHA V1 | 11 | 5 | 6 | 0 | 0 | 45.45% |
| MECHA V2 | 0 | 0 | 0 | 0 | 0 | N/A |
| MECHA V3 | 6 | 2 | 4 | 0 | 0 | 33.33% |
| MECHA V4 | 0 | 0 | 0 | 0 | 0 | N/A |

V3 retuvo seis de V1 en la misma dirección, eliminando tres coincidencias y dos discordancias. V2 rechazó las once de V1 (cinco CALIDAD_RESISTENCIA_INSUFICIENTE, cinco CALIDAD_SOPORTE_INSUFICIENTE, una RECUPERACION_ESTRUCTURAL_DEBIL). V4 rechazó las seis de V3 por ESTRUCTURA_INTERNA_NO_RECUPERADA. No sumar variantes superpuestas como operaciones independientes. Una segunda sesión presente en el ZIP no fue analizada ni incorporada: procedencia/partición sin confirmar.

Disposición: ninguna variante alcanza 60% en este estudio ni el mínimo de evidencia para promoción. No ajustar geometría retrospectivamente para alcanzar un objetivo; explorar hipótesis de familias diferentes mediante partición de desarrollo explícita y congelar antes de evaluación independiente. Estos resultados son comparaciones de cotizaciones observadas, no resultados de órdenes, pagos, ejecución o certificación de frescura. No autoriza operaciones ni aprendizaje. No se modificaron vetos SUCIO/CAOTICO, código de producción ni reglas de selección.


## Anexo — CHOCH, EMA, ruptura/retest y continuación (desarrollo)

Misma captura consumida, manifiesto SHA256 arriba. Comparador reproducible `comparar_familias_intravela_desarrollo.py` (commit `7e89d46`). Reutiliza detectores congelados sin cambiar umbrales: 24 barras para BASE/retest/continuación, 181 para BASE/CHOCH/EMA (ventana del comparador histórico). Se ejecutó con segmentos originales, hash verificado y contexto causal exacto; la cobertura de 24 barras y todos los conteos de BASE coinciden con el replay íntegro anterior. Sin abrir la segunda captura. Los precios son referencias observadas, no resultados del bróker.

| Contexto | Detector | Oportunidades | Candidatos | Coincidencias | Discordancias | Planos | No verificados | % binario |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 24 | BASE | 1046 | 17 | 8 | 8 | 1 | 0 | 50.00 |
| 24 | RUPTURA_RETEST | 1046 | 4 | 3 | 1 | 0 | 0 | 75.00 |
| 24 | CONTINUACION_TENDENCIA | 1046 | 0 | 0 | 0 | 0 | 0 | N/A |
| 181 | BASE | 232 | 2 | 1 | 1 | 0 | 0 | 50.00 |
| 181 | CHOCH_BASE | 232 | 36 | 12 | 23 | 1 | 0 | 34.29 |
| 181 | CHOCH_ESTRUCTURAL_V1 | 232 | 5 | 0 | 5 | 0 | 0 | 0.00 |
| 181 | EMA_BASE | 232 | 59 | 33 | 26 | 0 | 0 | 55.93 |
| 181 | EMA_ESTRUCTURAL_V1 | 232 | 1 | 0 | 1 | 0 | 0 | 0.00 |
| 181 | EMA_ESTRUCTURAL_V2 | 232 | 1 | 0 | 1 | 0 | 0 | 0.00 |

Los cuatro presupuestos (0/5/20/100 ms) tienen conteos idénticos. Contexto 181: 225 idénticos a recepción, 7 incompletos, 232 idénticos a normalización; 58 por EURUSD, GBPUSD, USDINR y USDJPY, ninguno por AUDUSD debido a continuidad requerida. Regímenes 134 RANGO, 95 MIXTO, 3 TENDENCIA_ALCISTA. V1 y V2 de EMA coincidieron en la misma única secuencia 180451 (put, discordancia). En EMA BASE, call 14/23 y put 19/36 son desgloses descriptivos posteriores, no reglas de selección. No seleccionar activos, direcciones o invertir CHOCH a partir de estos resultados.

RUPTURA_RETEST 4/1046 (0.38% cobertura); EMA_BASE 59/232 (25.43% cobertura). Retest supera 60% descriptivo con solo 4 resultados, EMA BASE no alcanza 60%; ninguno cumple tamaño/días o protocolo de evaluación independiente. No promoción, no autorización de PRACTICE operativo ni aprendizaje. Mantener mercados SUCIO/CAOTICO bloqueados. Próxima investigación: contraste prospectivo de las hipótesis en una partición de desarrollo explícita, sin optimizar retrospectivamente sobre esta captura.


## Contraste histórico y límite de evidencia (2026-12-19)

Se revisaron los informes versionados de desarrollo ya consumido (no se reejecutaron CSV históricos: no están versionados y no se localizaron los archivos originales por nombre en Library). Fuentes: `docs/RUPTURA_RETEST_RESULTADO_20261212.md`, `docs/PULLBACK_EMA_ESTRUCTURAL_V1_RESULTADO_20261213.md`, `docs/CHOCH_ESTRUCTURAL_V1_RESULTADO_20261213.md`. Resultados binarios retrospectivos: retest base 80/169 = 47.34%, EMA BASE 9741/19326 = 50.40%, CHOCH BASE 4259/8408 = 50.65%. Respectivos resultados de cotizaciones observadas en sesión intravela: 3/4, 33/59, 12/35. No combinar los denominadores: difieren fuentes, precio de referencia, contexto y dependencia. Los antecedentes no sustentan promover ninguna variante.

La segunda sesión del ZIP, `pilot_2ea404b643b34b7a88df290c8ced8f17`, manifest SHA256 `09aa26c1356bf2219f251202ccaa2358fb4fb3fc019614d893172b4fcd44ce41`, declara DEVELOPMENT_ONLY, INCOMPLETE, 83338 registros, 9 segmentos, evaluación sellada. Se consultó exclusivamente su manifiesto; no se abrieron segmentos. Excluida conforme al contrato del comparador. No es una reserva H.

Bloqueador de investigación: no hay otra captura intravela completa disponible. No repetir ni ajustar retrospectivamente el piloto para alcanzar 60%. Las ventanas C8 de 780 s no admiten aisladamente 24/181 barras de contexto más resultado; no concatenar sesiones ni relajar puertas. Propuesta para revisión (no autorización de colección): diseño separado de desarrollo profundo, sesiones completas de 4 h, horizonte mínimo 20 días UTC, ventanas y horarios fijados previamente para evitar concentración/selección, sin unir sesiones. Veinte sesiones de tamaño similar al piloto estimarían 611003940 bytes comprimidos (~583 MiB, no garantía y sin incluir fallos/metadatos). Reutilizar captura `--deep-context` ya disponible con un intento y límites vigentes; evaluar recursos, integridad y continuidad antes de admitir cada sesión. No comenzar C8 ni alterar su diseño por esta propuesta. La sesión piloto y los resultados anteriores siguen excluidos de H. H requiere una partición ulterior, candidato congelado y puertas independientes íntegramente conservadas.

No se cambiaron archivos productivos, reglas, exposición, mercado SUCIO/CAOTICO ni aprendizaje. No se generaron ni ejecutaron órdenes.
