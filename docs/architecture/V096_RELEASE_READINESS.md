# Release readiness v0.9.6 — outstanding evidence

Last verified baseline: b113776, 290 passed (run 48249303053). Integrated review is research-only. No production authorization.

## Required external acceptance
- Broker demo: verify market observation timestamp schema, instrument size rules, history completeness and refresh time with actual configured credentials. Never submit orders.
- Macro: capture before Berlin 06:45; verify manual inputs and original publication vintages; do not reconstruct an earlier snapshot using revised data.
- Calendar: obtain official EUR calendar feed, confirm coverage of all relevant releases and holidays; supplementary provider usage rights and attribution must be verified before deployment.
- CHF: obtain permitted historical benchmark data and assess methodological equivalence against official daily spot-rate data. No automatic substitution.
- Hosted: verify Streamlit release SHA, private access, TLS/storage and scheduled report/journal/performance lifecycle with isolated database. Do not enable scheduling before acceptance.
- Forward paper results: no profitability claim from unit tests. Collect actual forward evidence.

Frozen v11.1 parameters untouched. No paid services authorized. No production merge until blockers resolved.
