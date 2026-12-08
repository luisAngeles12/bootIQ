# BootIQ V3 — Phase 6.10.7-A
## Prospective validation protocol v1

Status: protocol design only. No candidate accepted, no trading authorization.
PRACTICE only; never REAL. No production memory updates or changes to
strategy thresholds, TOP20, timing guard, exposure limits, expiry or dirty-market vetoes.

### Prior evidence and exclusions
TRAIN: 933 canceled signals, 452 hypothetical wins, 481 losses.
Previously consumed OOS: 367 signals, 175 wins, 192 losses; A/B/C union
13 wins out of 39, negative hypothetical PnL. These data are not independent
confirmation data anymore. R2 contextual: 7 confirmations, 4 wins, 3 losses;
incremental union PnL -0.17 units; rejected for operational promotion.
No post-hoc selection of R2 winning assets or subtypes.

### Data and candidate freeze
1. Collect new, timestamped PRACTICE historical M1 candles offline, preserving
   raw bytes, asset, source, UTC coverage, SHA256, gaps and duplicates.
2. Require all prospective evaluation timestamps strictly later than the
   latest timestamp consumed by any previous research dataset. Audit the
   actual maximum across all prior datasets; do not rely on a guessed date.
3. Split future research data chronologically into development and untouched
   evaluation; choose exact cutoffs before inspecting outcome labels.
   Reserve boundary warmup candles for feature computation only; no training
   label may mature inside the evaluation partition.
4. Before opening evaluation outcomes, commit candidate code, feature list,
   decision rule, all hyperparameters, cost assumptions, dataset manifest,
   and stopping rule. No eligible candidate exists as of this protocol.
5. Record every attempted candidate. A failed evaluation consumes that
   evaluation set; any revised candidate requires fresh independent data.

### Proposed acceptance gates (research only)
Freeze these gates before candidate evaluation; changes require a new
protocol version and fresh data. A candidate is not approved for LIVE by
passing these gates.
- At least 200 eligible, non-overlapping, chronologically selected outcomes
  across at least 20 UTC calendar days; at least 10 days with outcomes.
  No selection on realized outcomes. Stop at the first fixed evaluation
  horizon declared in the candidate manifest, not on reaching a favorable WR.
- Report all eligible opportunities, selected count, coverage and exclusions.
  Minimum coverage 5% of predeclared eligible opportunities; report time and
  asset concentration. No partial TOP20 claimed as LIVE parity.
- Observed WR >= 60%; one-sided 95% lower confidence bound > break-even at
  the declared payout. Binomial interval is descriptive when dependence
  remains; additionally require a predeclared day-block bootstrap lower
  bound for mean unit PnL > 0, with fixed seed and resampling count.
- Net hypothetical PnL > 0 at payout 0.83 and at stress payout 0.75, unit
  stake, no compounding. Report actual payout when available, separately.
- At least 60% of active UTC days positive; report every day, asset and
  non-overlapping chronological block of 20 outcomes, including failures.
- Compare against frozen matched baseline on the same source universe.
  Report candidate-minus-baseline PnL, coverage and uncertainty; do not
  interpret selective comparisons as causal improvement.
- If sample, data integrity or dependence requirements fail, result is
  INCONCLUSIVE, not PASS. Any performance gate failure is FAIL.
- For multiple candidates, declare the family and multiplicity correction
  before evaluation; prefer one frozen candidate per independent holdout.

### Safety and limitations
Offline close-to-close labels do not establish actual broker fills,
latency, payout or realized profitability. OTC observations can be
dependent even without overlapping horizons. Twenty days is a minimum,
not a guarantee of statistical independence. No profitability or 60%
win rate is guaranteed. Only after a separate review of independently
validated evidence may a PRACTICE-only forward validation be considered.
No change to production behavior is authorized by this document.
