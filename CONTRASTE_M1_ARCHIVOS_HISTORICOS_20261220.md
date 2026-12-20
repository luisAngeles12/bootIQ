# Cribado M1 histórico para ampliar investigación sin capturas largas

Se conserva fija MOV_COMPRESION_ALINEADA (commit e7d763b) y se
compara con su modalidad causal previa. También se criban las otras
once hipótesis ya implementadas y BASE, sin modificar parámetros.
No se usa esta aproximación para validar ejecución, selección operativa
ni aprendizaje. Los archivos históricos ya se habían utilizado en
investigaciones anteriores; el nombre "oos" no implica independencia.

## Nuevo cribador

cribar_compresion_m1.py: contexto de 24 velas cerradas contiguas y
dirección calculada antes de la vela objetivo; comparación apertura
contra cierre objetivo, no precio de entrada recibido. Rechaza OHLC
inválido, timestamps no alineados, duplicados, orden incorrecto,
asset mezclado y hash distinto. Salta ventanas con huecos y veto
existente. No reconstruye tick, spread, payout, latencia o fills.
Sin implementar disponibilidad de recibos en CSV. Los ficheros son
históricos; no usar un CSV con vela final aún abierta.

    python cribar_compresion_m1.py --capture SESSION --sha MANIFEST_SHA --replay-report REPORTE_CAUSAL
    python cribar_compresion_m1.py --csv CSV --sha CSV_SHA --asset ACTIVO --familias

## Contraste de proxy contra replay sobre dos capturas largas ya consumidas

Verificados los dos manifiestos (f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c
y 3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4).
Reconstrucción de M1 observada y comparación contra informes previos
de replay causal (se registra hash del informe derivado; no es
sustitución de la verificación de origen). 2092 ventanas evaluadas,
49 candidatos idénticos por activo/minuto/dirección; 0 exclusivos de
cada método. Etiquetas proxy -> replay de 100 ms:
28 MATCH->MATCH, 19 MISMATCH->MISMATCH, 1 MATCH->FLAT,
1 FLAT->MATCH. 47/49 etiquetas coincidentes (95.92%); los totales
binarios 29/48 coinciden en este conjunto por compensación, no por
identidad de etiquetas. No extrapolar esa paridad a otras fuentes o
situaciones.

## Archivos históricos recuperados de Library

Se inspeccionaron cuatro ZIP históricos y se utilizaron solo los
activos de los cinco ya definidos. data_backtest_oos_d55 (2).zip
no contiene ninguno de ellos. Los otros tres CSV corresponden a
activos y rangos distintos, no concatenados. No se toman otros activos
para seleccionar retrospectivamente ganadores.

| Archivo ZIP / activo | Filas | Ventanas evaluadas | Hash SHA256 del CSV |
|---|---:|---:|---|
| data_backtest_1m_actual_20260918_raw.zip / AUDUSD-OTC | 5000 | 4901 | 4aa28cedb609688a64d75a00cfa4caded8cef8e4308eae0ba7cabad24e9742d7 |
| data_backtest_oos3_d6_raw.zip / USDINR-OTC | 3000 | 2951 | af8f0bd771b4cd29f313de3a780a1bcc4459f438c58a142c635c97eb3edcb242 |
| data_backtest_oos.zip / EURUSD-OTC | 3000 | 2928 | 1fbda94a110aefffe06f5c173980a460e335254c742d20a8fb148c27faaa979c |

11000 velas, 10780 ventanas evaluadas, 144 ventanas con huecos
omitidas, cuatro bloqueadas por régimen. Cobertura de solo tres de
cinco activos en esta fuente. COMPRESION_ALINEADA: AUDUSD 43/100,
USDINR 24/55, EURUSD 27/51 binarios; 94/206 = 45.63%, seis planos.
Contrasta con 29/48 reciente (60.42%) pero la fuente y época difieren.
No demuestra eficacia sostenida; no promover esta candidata.

### Cribado de familias sobre los mismos tres CSV (apertura-cierre)

| Detector | Coincidencias / binarias | Planos | % |
|---|---:|---:|---:|
| BASE | 131/250 | 1 | 52.40 |
| GEO_BASE_UBICACION | 97/184 | 1 | 52.72 |
| GEO_RECHAZO_NIVEL | 170/310 | 4 | 54.84 |
| GEO_FALSA_RUPTURA_2 | 290/599 | 6 | 48.41 |
| GEO_PULLBACK_TENDENCIA | 0/0 | 0 | N/A |
| GEO_RECHAZO_TESTADO | 56/102 | 1 | 54.90 |
| GEO_RECHAZO_APROXIMACION | 130/247 | 4 | 52.63 |
| GEO_FALSA_RUPTURA_TESTADA | 93/187 | 1 | 49.73 |
| GEO_FALSA_RUPTURA_CONFIRMACION | 106/219 | 2 | 48.40 |
| MOV_COMPRESION_RUPTURA | 212/449 | 8 | 47.22 |
| MOV_COMPRESION_ALINEADA | 94/206 | 6 | 45.63 |
| MOV_AGOTAMIENTO | 86/165 | 5 | 52.12 |
| MOV_AGOTAMIENTO_ZONA | 43/90 | 1 | 47.78 |

Ninguno llega a 60%. Los resultados de los distintos detectores pueden
solaparse; no sumarlos como operaciones independientes. No seleccionar
subgrupos ganadores, ni ajustar parámetros sobre el mismo histórico para
declarar validación. Mantener fase de desarrollo. No hace falta otra
captura de 4 h para esta fase; continuar investigación sobre archivos
históricos existentes y solo cuando haya hipótesis robusta registrar
protocolo de datos nuevos con corte y horizonte fijados antes de abrir
resultados. El proxy no sustituye el replay prospectivo.

## Pruebas

189 pruebas focalizadas offline aprobadas, siete nuevas: ausencia de
anticipación de objetivo, huecos, duplicados/OHLC, diferencias de
etiquetas y faltantes, dirección distinta, hash/activo CSV y paridad
del cribado de familias. Configuración mínima simulada, no suite
completa, no conexión ni operaciones. No se altera bot ni memoria.
