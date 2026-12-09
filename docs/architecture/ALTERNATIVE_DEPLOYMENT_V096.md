# Alternative-source and local deployment decisions

Reviewed 2026-12-09.
- https://showmytrades.com/docs/api/economic-calendar : free keyless application integration and caching permitted; standalone resale/public calendar redistribution prohibited; credit recommended. Attribution added to UI. No completeness guarantee; remains supplementary.
- https://discount-bond-data.org/methodology.html : quarterly updates; Swiss daily observations are historical research only, not a live replacement.
- CHF macro gap blocks CHF-dependent candidates; shared market-strength dependencies and all account/calendar gates remain mandatory.
- Local macro archive: optional environment variable FXDASHBOARD_LOCAL_MACRO_DB points to a private local SQLite file in an existing directory. No default persistence, no cloud configuration change, no scheduler. Store only completed pre-06:45 evidence, never backfill. Hash is integrity evidence, not authenticated publication vintage.
- Existing PostgreSQL journal and scheduler remain unchanged. Full SQLite journal parity, backup/restore, private deployment, actual broker acceptance and production merge are outstanding.
