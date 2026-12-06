# FX Dashboard — architecture baseline (0.4.0-dev)

## Context and decisions
The pinned import from fxsignal retains the existing legacy Streamlit entry point and research modules byte-for-byte. The new entry point is dashboard.py. Do not edit the source repository. The public destination has independent history; credentials stay outside Git. Existing workflow files are archived/inactive. No orders, no new strategy tuning and no holdout evaluation.

## Component and data flow
```mermaid
flowchart TD
    UI[dashboard.py: Streamlit] --> P[fxdashboard.providers]
    P --> D[Deterministic synthetic fixture]
    P --> C[Capital demo hourly market data]
    P --> M[Inherited macrodata fetchers and manual inputs]
    UI --> R[fxdashboard.report: descriptive domain services]
    P --> R
    R --> S[Closed common NY-session prices and factor scores]
    S --> T[Charts, matrix, audit, daily Markdown and CSV]
    UI --> F[Read-only frozen research and journal summaries]
```

As-is: imported app.py combines live data, manual macro inputs, risk/entry engine and intelligence in one Streamlit script. Price adapters use hourly open-time timestamps. Macrodata provides audit/provenance and manual CB/PMI values. The inherited forward journal is a CSV-based GitHub Actions job; it is not enabled in the new repo. Keep frozen logic unchanged.

New reporting layer: provider interfaces return a single dated snapshot; pure report functions filter incomplete candles, construct common completed NY-session relative currency levels, compute descriptive factors and ranks, and return a portable report. Missing active inputs block composite scores. Only an explicit universal PMI omission is permitted. New completed-session strength differs from the frozen historical test feature; it is not a validated forecast. Fixed historical scales are used for descriptive display only. Latest incomplete sessions, source errors, and demo mode are disclosed.

## Deployment and configuration
- Local: pip install -r requirements.txt; streamlit run dashboard.py
- Streamlit Cloud: choose anbharad/fxdashboard, tested branch, dashboard.py, Python 3.12.
- Demo works with no secrets. For market observations, use a Capital.com DEMO API key (demo=true), or — by explicit opt-in — the LIVE server read-only (demo=false plus allow_live_readonly=true). The client allowlist permits only login and price/market reads in both cases; no account, position or order endpoints. See .streamlit/secrets.toml.example. Optional [bls] key. Never fund a live account for this app or paste credentials into GitHub.
- Live data is requested only by an explicit refresh; the app does not fetch secrets from the old deployment.
- No account sizing, order placement or scheduled jobs.

## Deferred architecture (requires approval/configuration)
Durable append-only forward journal in PostgreSQL with model version, effective weight hash, as-of timestamps, outcome maturity and deduplication; one independent scheduler in Europe/Berlin; validated point-in-time event/consensus feed; central bank statement collection plus evidence-linked structured AI analysis with human review; separate storage and deployment secrets; automated source monitoring. Do not activate copied scheduler or use the descriptive report's weights as a trading signal.

## Acceptance checks
Regression suite, synthetic Streamlit smoke test, missing-data and closed-bar tests. Live integration test and cloud deployment require account setup. Review CI before merging. Existing 2024–26 holdout stays untouched.

## 0.4.1 public-data deployment
ECB 90-day XML reference rates supply a separate keyless daily observation mode. USD values are derived as USD-per-EUR divided by currency-units-per-EUR. No fake hourly candles, OHLC, exact observation timestamps or automatic fallback. Fetching official macro data is independent of reference-rate availability. Recent operational observations are not used in backtests or for holdout evaluation. Historical strength uses the descriptive fixed scaling already in the dashboard. Central bank/PMI manual values, missing CHF yields and other source limitations remain visible. For true hourly market observations, use the separate demo broker credentials. All modes remain research-only.
