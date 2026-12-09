# v0.9.6 release acceptance

Baseline 16461fa: 312 passed, 351 warnings, regression run 48284416435. Isolated PostgreSQL run 48284416413 passed security, macro roundtrip, duplicate prevention, backup/restore and tamper detection.

The existing Streamlit Release Acceptance workspace performs read-only hosted archive and Capital.com demo quote diagnostics after archive password authentication. No production writes, order endpoints, new database or subscriptions. It records observation time; results are historical diagnostics, not continuous monitoring.

External gates remain: real hosted read-only check, independently validated contract sizing and provider timestamps, complete calendar and macro release-vintage evidence, CHF freshness, source rights, actual forward paper performance. Main remains v0.9.5. Do not enable scheduled macro writes or merge as operationally accepted until evidence supports it. A research-only preview is distinct from an accepted trading system.
