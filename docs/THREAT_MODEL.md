# Local threat model

The browser, user-supplied records and model output are untrusted. The local operator, application process, database and file root share a trust boundary. Only synthetic data is allowed.

| Threat | Controls | Residual exposure |
| --- | --- | --- |
| Account misuse | Argon2, hashed expiring sessions, logout, loopback hosts, 60 login attempts per process per minute | Shared demo password, process restart resets limits and a user can exhaust the shared quota |
| Request forgery and script injection | Strict HttpOnly cookie, custom mutation header, no cross-origin grant, escaped rendering, API frame and content-type headers | Same-origin compromise and malicious extensions |
| Cross-tenant references | Membership from session, scoped parameterized SQL, composite keys, role checks and patient lookup | Application-level enforcement depends on every query. No independent database row policy |
| Malicious files or JSON | Size limits, filename and content checks, protected reads, typed FHIR graph and explicit confirmation | Parser isolation is limited. Synthetic acknowledgement cannot prove origin |
| Clinical misinformation | Approved evidence, bounded selection, source checks, human decisions and immutable history | A misleading approved source or undetected prompt injection remains possible |
| Leakage and tampering | Request IDs, generic failures, scoped audit history and aggregate metadata | Exports, backups, source text and conversation records need local protection. Audit rows lack tamper-proof storage |

APP_ENV defaults to local. API startup rejects values outside local and test. Never expose the demo externally or reuse its database for deployment. Independent accounts, secret rotation, TLS, separate database grants, retention controls, distributed rate limits and security testing of a deployed configuration remain open. No clinical or regulatory assurance is implied.
