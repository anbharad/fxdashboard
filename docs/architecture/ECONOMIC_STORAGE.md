# Economic expansion and research archive 0.5.3

First scope: US BLS public monthly nonfarm payroll level, unemployment rate and CPI-U index, plus BEA real GDP distributed by FRED. Keyless collection, bounded responses, period and numeric validation, source URL, retrieval time and content SHA-256. Latest revised vintage only, not point-in-time release data. No changes to frozen macro scores. More currencies, official release schedules and licensed consensus remain open.

Storage: append-only content-addressed snapshots using parameterized SQL, schema version, UTC as-of and record timestamps, integrity hash and duplicate prevention. SQLite for local development; optional PostgreSQL using psycopg with mandatory encrypted transport. Local PostgreSQL service in CI tests SQL compatibility, not hosted authentication or certificate verification. Production requires private database, least-privilege roles, backup and retention policies; sslmode=require encrypts but does not verify server identity, stronger verify-full should be configured in a subsequent hardening step. No claims of tamper-proof storage. Initial UI writes only public economic observations after password gate. No automatic account/broker payload writes. Archive categories reserved for future report, calendar, news and evidence integration.

Optional Streamlit Secrets:
```toml
[storage]
dsn = "postgresql://USER:PASSWORD@HOST:5432/DATABASE"
review_password = "STRONG_SEPARATE_PASSWORD"
```
Choose free-tier hosting only after reviewing quotas, region, licensing and privacy. No account provisioned or spending authorized. Keep all credentials out of Git. Database provisioning, deployed connection and durable retention tests remain production acceptance gates.
