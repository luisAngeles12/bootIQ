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
