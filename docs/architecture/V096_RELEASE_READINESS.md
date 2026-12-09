# v0.9.6 release acceptance

Verified baseline a35c3f9: 316 passed, 359 warnings, regression run 48284879267. Isolated PostgreSQL run 48284879298 passed security, macro roundtrip, duplicate prevention, backup/restore and tamper detection.

The existing Streamlit Release Acceptance workspace performs read-only hosted archive and Capital.com demo quote diagnostics after archive password authentication. No production writes, order endpoints, new database or subscriptions. It records observation time; results are historical diagnostics, not continuous monitoring.

External gates remain: real hosted read-only check, independently validated contract sizing and provider timestamps, complete calendar and macro release-vintage evidence, CHF freshness, source rights, actual forward paper performance. Main remains v0.9.5. Do not enable scheduled macro writes or merge as operationally accepted until evidence supports it. A research-only preview is distinct from an accepted trading system.

## Research-only release checklist

1. Verify final release candidate SHA in both CI pipelines and review changed files.
2. Confirm existing Streamlit entry point dashboard.py, existing secrets and private access; do not copy credentials into GitHub issues or chat.
3. Keep FX_MACRO_CAPTURE_ENABLED unset/false. Do not change existing report scheduler settings.
4. Review PR #33 for research-only release, distinct from trading authorization. Main remains unchanged until approved merge.
5. After approved deployment, verify version banner, navigation, password-protected read-only acceptance, archive TLS and Capital demo diagnostics. Record observed UTC and release SHA without credentials.
6. If hosted smoke fails, roll back using previous known-good main release and recheck archive compatibility. No schema migration in this candidate.
7. Independently validate source usage, full calendar, publication vintage and broker quantity mapping before any operational trading acceptance. Forward validation is not provided by unit tests.
