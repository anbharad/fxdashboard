# Intermarket intelligence v0.5.5

## Scope and rationale
Public FRED-distributed daily WTI, Brent, S&P 500, VIX, US Treasury 2Y and 10Y observations, plus independently collected ECB daily FX reference rates. Source metadata, units, retrieval time, date, hash and status are visible. Respect each original publisher's data usage rights; the availability of a public series does not confer redistribution rights. No article content, credentials, orders or new expenditure. Gold spot and non-US yield spreads remain open; no invented proxies.

## Transformations
Price/index changes are 100 times log price ratios; nonpositive values produce missing log returns. Yield changes are basis points (100 times change in percentage points). US curve is 10Y less 2Y at matching observation dates. Relative currency log levels are ECB-derived USD values less the six-currency cross-sectional mean, including USD. Cross-asset correlations use matching endpoints, reject gaps over four calendar days, at least 20 intervals and maximum selectable 30/45/60 observations. No forward fill. Dates do not prove simultaneous intraday fixes. Stale asset series (>7 calendar days) excluded; detailed freshness/holiday calibration remains open. Correlations are descriptive, not causal forecasts or scoring inputs.

## Acceptance
Regression tests cover missing values, duplicates, future dates, negative oil values, aligned intervals, stale blocking, insufficient observations and Streamlit navigation. Live smoke requires usable observations, ECB reference rates and at least one valid correlation; per-series failures remain visible. No complete source-coverage claim from partial live success. Production deployment, archival integration and usage-right review remain acceptance gates.
