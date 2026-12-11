# C.7.24.1–2 — Connected incremental diagnostic interruption
2026-12-11. Operator console evidence, local HEAD dcb7dea.
Root: data_diagnostico_incremental_c724. Plan [1797020100,1797023700), four 900s blocks.
Two COMPLETE blocks: 12661 and 12651 records; 25312 total, 2611635 verified bytes.
Both sufficient: raw and clean 14/15 minutes each. Flagged 60 and 69 respectively.
Admission 0 (timer resolution), 0.062 s; post supervisor 3.203, 3.110 s.
Coverage measurement 9.704, 9.093 s. Supervisor 801.640, 792.500 s.
Third block RUNNING at inspection, fourth absent. No final audit.
Third pilot INCOMPLETE, PILOT_PENDING, supervisor RUNNING.
Compressed segment 10000 records, both stored and decompressed SHA256 matched manifest.
Partial segment 1356 parseable records, zero invalid JSON, sequences 10006–11361.
Total observed 11356, receive span 697.5751999 s, 89.43% of 780s target.
Windows System event 41 at 18:58:57 local; 6005 and 6008 at 18:59:06.
6008 reports unexpected shutdown 16:47:32; last receive 16:56:48 local.
Discrepancy 9m16s unresolved. Unexpected shutdown confirmed; exact mechanism and causal timing not established. No Python processes listed after restart.
Recovery command returned INTERRUPTION_RECORDED, interrupted_index=2.
Original progress SHA256 a7750d9828bc71648794ef168a955adec5825643f11a5c3c4c4478028a89597b.
Partial 1813155 bytes SHA256 821a485bc829cfad3bc091000a982e934c5c60127c407ec6678b1ab652ae8765.
Verified 2 blocks, 25312 records, 2611635 bytes. partial_certified=false.
All authorization and coverage flags false; evaluation_sealed=true.
Recovery status reports transition success; independent reread of persisted journal still pending.
No new broker activity, no strategy changes, no C.8 authorization.
Next: durable progress telemetry and offline restart design, including explicit FAILED/MISSED handling, full verification at restart, immutable evidence and original horizon. No automatic resumption from this expired diagnostic.
