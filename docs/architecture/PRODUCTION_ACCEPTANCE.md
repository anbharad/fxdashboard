# Production acceptance gates (not accepted)
## Completed code scope
Public and broker read-only dashboard, six-currency macro context, central bank evidence/NLP, policy calendar, news metadata, economic observations, intermarket context, optional private archive, scheduled report collector, forward journal and descriptive performance. Supervisor records family execution and source-level degradation; no autonomous orders or AI approval. The performance evaluator remains a separate read-only archive action.

## Mandatory gates before operational acceptance
- Regression and live smoke pass at exact release SHA.
- Test full scheduled report -> PostgreSQL -> journal -> outcome -> performance against isolated PostgreSQL, including failures and duplicate runs.
- Provision private PostgreSQL, verify TLS hostname/CA, least privilege and backup/restore. Configure Streamlit [storage] dsn/review_password and GitHub FX_STORAGE_DSN secret; only then set FX_REPORTS_ENABLED=true.
- Verify Streamlit running release and archive access; run actual scheduled sessions at 07:00 Berlin and 09:00 New York, inspect actual timestamps and delays.
- Resolve or explicitly accept each source gap (CHF unemployment and 2Y freshness, RBA/IMF news, JPY/CHF news coverage, gold, international GDP/CPI, non-US yield spreads, release consensus). No claims of complete coverage.
- Review data-use rights, free-tier quotas, private deployment, credentials and retention. Shared password is not enterprise authentication.
- Forward observation and dependence-aware statistical validation require future data. No predictive edge or trade authorization implied by operational acceptance.
- Original fxsignal repository and frozen strategies remain untouched.
