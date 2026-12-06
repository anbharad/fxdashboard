# Central bank intelligence 0.5.0

A separate workspace in dashboard.py. Official-source discovery for Fed, ECB, BoE, BoJ, SNB and RBA. HTML and PDF text extraction, exact domain checks, bounded redirects/size, source SHA-256, retrieval UTC, date and manual baseline floor. Failed discovery/older data is not treated as latest. Source adapters depend on current website markup; live smoke is diagnostic, not guarantee.

AI extraction: optional OpenAI Responses API with strict JSON schema. The model sees only the public statement and classification instructions, not account secrets. The review password is a session access gate to paid calls; use a private deployment for stronger access control. No tools available to the model. Exact evidence matching, no claim of semantic verification. Human approval required. Fixed weights guidance .40, inflation .25, votes .15, growth .10, statement change .10. Single-statement v1 cannot classify change; it stays unknown. No silent renormalization: hold bias +1/0/-1 only if all possible missing-factor contributions leave the result in one threshold band (±.30), guidance present and coverage at least .65. A cut/hike scores -2/+2 after approval; policy rate is descriptive. These weights are design assumptions, not validated signals.

Session-only approval overlay for descriptive scores. Requires explicit checkbox, fresh snapshot after approval, source date no older than inherited manual data, and age <=120 days. No synthetic overlay. Revocation or changed document invalidates approval. No writes to cb_decisions.csv, frozen journal, strategy code or original repository. The audit includes official URL, fingerprint, approval timestamp and model; evidence JSON export is available. Persistent storage, scheduled ingestion, paired-statement comparison, authenticated reviewer identities and live AI validation are deferred.

Streamlit Secrets (optional AI; configure in new app only):
```toml
[openai]
api_key = "YOUR_OPENAI_API_KEY"
model = "gpt-4o-mini"
review_password = "YOUR_STRONG_REVIEW_PASSWORD"
```
API usage is separately billed. The collection button works without an API key. Choose Central bank intelligence in Workspace, collect, inspect, analyse, approve, return to Currency dashboard, enable overlay and refresh. Do not expose keys in Git.

## 0.5.1 keyless NLP
Local Python rules use institution-specific decision subjects, conservative policy phrases, negation/context exclusions, exact statement quotations and the existing coverage/interval scoring. Unknown is not neutral. Batch local analysis and session-only explicit review require no API key; paid optional analysis still requires reviewer access. Previous statements are collected from official listings for a side-by-side evidence comparison; no assumption of consecutive dates and no numerical change-factor contribution. Classifications remain hypotheses and are not an automatic trading or forecast signal. Historical independently labeled decision/bias accuracy is not established by fixture tests. No shared approval state or credential changes.
