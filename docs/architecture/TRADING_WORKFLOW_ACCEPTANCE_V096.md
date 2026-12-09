# v0.9.6 trading workflow acceptance audit — 2026-12-08

Baseline evidence: run 48154656499, commit 66858c8b7172b54df15b15a37af1a11d90a142e3: 241 passed, 303 warnings. This is not operational acceptance.

## Existing implementation and coverage

- fxsignal/signal.py daily_plan and evaluate: macro scores, higher timeframe gates, freshness flags, market confirmation, hard skips, primary/backup ranking.
- fxsignal/engine.py: closed-candle liquidity sweep, break of structure, displacement, FVG, retest, M5 confirmation; tests/test_spec.py exercises positive and negative paths.
- fxsignal/risk.py: Gate 0, daily/weekly budgets, exposure cap, stop/target, minimum R:R, no chase, spread and position size checks.
- dashboard.py: descriptive H1/HTF context and manual event calendar, not a fully integrated entry execution workspace.
- Broker order endpoints are blocked; retain read-only scope.

## Open safety findings (code inspection, not reproduced runtime defects)

| ID | Finding | Required acceptance evidence |
|---|---|---|
| A01 | evaluate passes conversion function based on evaluation now, not historical order time | Replay with changing conversion quotes; prove no future data used for sizing |
| A02 | live_quote fallback ignores returned timestamp and can supply a current quote for a historical confirmation | Reject missing, future, stale or mismatched quote timestamps |
| A03 | make_check computes Gate 0 once and primary/backup share account state | Revalidate account and aggregate risk immediately before manual execution; demonstrate simultaneous candidate handling |
| A04 | gate0 accepts unvalidated account values; negative position risk and nonpositive equity/high can distort budgets | Validate finite positive equity/balance, nonnegative counts, reserves and position risk; fail closed |
| A05 | position sizing uses balance while open risk and budgets refer to start-day/week equity | Reconcile percentage denominators and verify conservative risk across unequal equity baselines |
| A06 | spread check does not explicitly reject crossed/zero/nonfinite bid/ask or invalid median | Negative tests for market quote quality and conversion validity |
| A07 | events supplied by caller; empty list can pass event gate without coverage evidence | Explicit current calendar coverage/manual review evidence before execution; provisional sources cannot silently grant eligibility |
| A08 | H1 dashboard snapshot does not contain M5 executable quote history | Separate entry workspace acceptance with M5/M15/H1 data, 20-day window spread history, actual instrument units and quote freshness |

Do not modify frozen parameter set or risk semantics without specification review. Safety remediation should be separately reviewed and tested. Until then retain research-only operation; do not promote EXECUTABLE diagnostic outputs to trade permission.

## Release boundaries

- Fresh CHF two-year spot-rate alternative remains unapproved; no substitution.
- Official EUR release calendar remains unconnected; supplementary data is informational.
- Hosted Streamlit, storage TLS, isolated PostgreSQL end-to-end scheduled report/journal/performance, recovery, and usage rights remain outstanding under PRODUCTION_ACCEPTANCE.md.
- Paper-trading forward results are future evidence, not established by unit tests.
- No new paid service or autonomous orders.
