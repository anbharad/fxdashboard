# Consolidated research release candidate

Baseline 115932e: 334 regression tests passed (48395676393); isolated PostgreSQL acceptance passed (48395676133). Operator supplied hosted EUR/USD WebSocket VALID, 0.343 seconds age, 2026-12-09 20:17 UTC. Other pairs not independently verified.

Entry workspace now uses configured demo or explicitly authorised live read-only broker, authentication selection and environment-scoped history. Integrated review fetches bounded current streaming evidence and passes a time-checked callback to the existing engine. Historical candle-open quotes retain precedence and the existing as-of rule rejects observations after entry time. Current quotes are distinct diagnostic evidence, not historical fill prices or permissions.

Remaining gates: actual seven-pair history and integrated hosted run; contract quantity/step/stop equivalence; pre-cutoff durable macro capture and publication vintages; complete calendar and CHF data or restrictions; forward paper execution validation. No strategy changes, order endpoints, scheduler activation or new subscriptions. Do not label trading operationally accepted.

Batch 2: quantity metadata and illustrative constraint checks (not certified unit mapping); explicit rollback-only hosted insert/read probe; scheduler verifies durable cutoff record after persist; isolated PostgreSQL CI enabled on candidate. Hosted write probe does not establish durable commit. Scheduler remains disabled. Source: https://open-api.capital.com/ and https://help.capital.com/hc/en-us/articles/4403989787538-What-is-the-minimum-trade-size .

Batch 3/4: 348 regression tests and isolated PostgreSQL passed at ea44571. Research levels and linked operator-reported simulated trade observations, distinct from real fills and costs. No aggregate performance claims from manual self-reports. Release candidate version remains subject to final CI and hosted acceptance.
