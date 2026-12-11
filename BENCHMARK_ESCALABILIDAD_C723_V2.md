# C.7.23 — Benchmark offline real
Fecha 2026-12-11; HEAD local 15dc837; salida aportada por operador.
Root data_diagnostico_multibloque_c722_v2.
4 bloques, 50329 registros, 5166994 bytes verificados, 38 entradas snapshot, 5194348 bytes snapshot.
Full seconds: 15.3581704, 14.9757413, 14.8020201.
Snapshot seconds: 0.0389273, 0.0387533, 0.0402168.
Mean full 15.0453106 s; mean snapshot 0.03929913 s; ratio of means approximately 382.84; mean individual speedup 383.0094.
Reduction approximately 99.74%. Snapshot compares exact bytes and tree against ephemeral baseline; not independent semantic verification.
Cooperative locks; external concurrent writers excluded. No guarantee against simultaneous external mutation or replacement of both data and trusted baseline.
No production coordinator changes. No collection, trades, learning or coverage authorization; H sealed.

## Next bounded verification design
Keep existing full registry verifier unchanged. Separate experimental incremental verifier with in-process trusted receipts established by full semantic verification of each newly completed block. Verify byte snapshots of a bounded recent window; earlier blocks remain provisional until a full end-of-horizon audit. Explicitly disclose delayed detection outside window; no semantic admission of historical data for learning based on cache. On process restart reconstruct trust via full verification offline; no automatic resume. No persistent cache treated as authority.
Test duplicate evidence, journal alteration, snapshot mutation, incomplete capture, restart and tamper outside window detected by final audit. Measure actual 1920-block metadata simulation separately from real byte throughput. Do not claim full historical tamper detection on every admission with bounded reads. Do not change C.8 authorization or strategy.
