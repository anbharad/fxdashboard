# v0.9.6 international source acceptance

Evidence: GitHub Actions run 48059066339, commit 3d598b4573e58d2d7b7dc2434c51b29a5ed2d085, 2026-12-08. Regression run 48059066478: 185 passed, 261 warnings.

| Source | Observed result | Acceptance |
|---|---|---|
| SNB rendoblid | 2025-07-31 observation; obsolete | Rejected for live scoring |
| SNB rendeiduebd | CSV, 1252 lines, publication 2026-12-01 14:30, latest dataset date 2026-11-30; CHF / 2J mapping present | Historical candidate only; exact latest CHF 2J observation and freshness must be checked |
| Eurostat release calendar | HTML, no static ICS links; FullCalendar scripts present | Not connected |
| IMF | Existing RSS adapter in news.py | Live coverage needs verification; no duplicate adapter |

Eurostat official instructions: https://ec.europa.eu/eurostat/web/products-eurostat-news/w/wdn-20231115-1 . Generate the subscription URL using Want to subscribe? on https://ec.europa.eu/eurostat/news/euro-indicators/release-calendar . Configure FXDASHBOARD_EUROSTAT_ICS_URL only after verifying the payload. Weekly schedules are confirmed on Fridays for the next week; longer horizons are provisional (https://ec.europa.eu/eurostat/web/products-eurostat-news/w/wdn-20260105-1). Do not equate an explicit event time with confirmed scheduling.

No missing yield substitutions, new trading permissions, or strategy threshold changes. Draft PR 33 remains blocked on source and hosted acceptance.
