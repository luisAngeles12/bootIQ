# C.7.22 — Diagnóstico multibloque completo

Fecha 2026-12-11. Evidencia aportada por operador mediante salida de consola; sin inspección directa remota de archivos locales.
Root data_diagnostico_multibloque_c722_v2. Plan fijo [1797009300,1797012900), cuatro bloques de 900 s, un intento por bloque, 780 s de captura solicitada por bloque.
Resultado MULTIBLOCK_DIAGNOSTIC_VERIFIED, cuatro PILOT_ACCEPTED, cuatro CONNECTED_DIAGNOSTIC_RECORDED.
PRACTICE; balances inicial/final 8398.5 en los cuatro pilotos.
50329 registros verificados, 5166994 bytes de evidencia verificada, 4/4 suficientes.
56/60 minutos con presencia bruta completa, 55/60 con presencia sin bandera; no equivale a continuidad.
46535 NO_DIAGNOSTIC_FLAG, 3794 FLAGGED. Motivos solapados: WARMUP_OR_RECOVERY 3794, RELATIVE_OFFSET 3434, STREAM_GAP 66, GLOBAL_GAP 9.
Sin duplicados detectados, fuera de orden ni timestamps sin resolver según auditorías de piloto.

| index | records | raw minutes | clean minutes | flagged | admission s | supervisor s | post supervisor s | coverage s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|0|12647|14|13|2145|0|793.641|3.922|13.156|
|1|12624|14|14|24|3.735|791.359|7.453|11.500|
|2|12662|14|14|161|7.500|791.485|11.422|11.265|
|3|12396|14|14|1464|11.203|815.938|15.062|11.532|

Final reconciliation 15.141 s. Max internal gaps by block across streams 11.125, 1.156, 3.312, 27.531 s.
Sessions and manifest SHA256:
- pilot_b7672fd8141f4789b6b48d7a1b2a8b3c faf4712264e40b184cf6027e587a004ca898bfc5ed27e3a029b8bf838faf541f
- pilot_aa1c18363240413686fbe4f148b8e935 1896bf67254435bbb19439fcf5951cfa23a034b5418f1601c234fe97ba0bc4da
- pilot_a227f398945c44f48a49068c1ef0a636 11c7e30841acd93dcc645c9bdb25c2464648e6126f3ccbef93c54f61072d59b6
- pilot_e7c1cdbf0641463bae239cf812f4be09 1e4d6d3fee9fa773f2a879c540fa5b6ce7596b0e5e6a5d9502dca448cef03271

## Decision
Current full prior reconciliation on admission and record exhibits approximately 3.75 s incremental cost per prior block in each phase, with only four observations. At 780 s fixed capture, 870 s required remaining and 2 s nominal start offset, admission budget is approximately 28 s; extrapolation suggests failure around ninth block, not measured. Do not extrapolate as guaranteed runtime.
Preserve full integrity validation. Next design bounded incremental verification with explicit threat model, audit checkpoints, tamper tests and measured performance; no weakening existing admission rules. Consider separate fixed diagnostic versus development horizons. No automatic authorization of C.8, trades or learning. H sealed. No evidence of predictive edge or 60% sustained win rate.
