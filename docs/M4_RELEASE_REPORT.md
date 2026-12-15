# CareFlow AI release verification

## Interview demo addendum

On 2026-12-14, the repository gained `python dev.py demo-init`, `demo-start` and a guarded `demo-reset --confirm-careflow-interview-demo`. They select only the local `careflow_interview_demo` database, with a marker checked before deletion, and a separate blob directory. The original database was not reset. Both existing Edge browser regression suites passed against the demo database before its final reset. The full automated suite passed 27 backend tests, two portable checks, Ruff, Biome, TypeScript and the Next production build. A production frontend, local API and worker then passed the scripted interview capture and remained healthy. [Sixteen screenshots](screenshots/interview/01-login.png) were captured at 1440×1000. The tested correction was the intentionally injected 12.3 to 12.8 g/dL fixture. The cited answer showed 12.8 and 13.1 g/dL, and the blood-type question abstained. The script also opened summaries, FHIR, evaluations, operations and audit. See [the exact five-minute walkthrough](DEMO.md).

The interview demo readiness decision is **PASS locally**. The overall M4 portfolio release remains **PARTIAL PASS** because independent held-out evaluation, live AI verification and public deployment remain unverified. Browser regression runs are intentionally mutating and must be followed by the guarded demo reset before a presentation. Demo blob files from previous resets remain unreferenced on disk.

Verified locally on 2026-12-14. Decision: **PARTIAL PASS**. M0 through M3 were locally accepted in prior milestone reports. The current M4 branch adds bounded provider settings, an embedding dimension guard, a measured retrieval comparison and corrected numeric display. The isolated interview demo and 16-screen capture passed. Independent held-out evaluation, hosted deployment and live model verification remain open.

## Product and implementation

CareFlow AI is a synthetic healthcare document workflow demonstration for technical interviews. Users upload text or text-based PDF records, inspect extracted facts and original pages, correct and approve them, then ask patient-scoped questions with source citations. Administrators can inspect audit records, FHIR R4 subset exchange, versioned clinical summaries, offline evaluations and operation metadata. No real clinical use or customer adoption is claimed.

```mermaid
flowchart LR
 Browser[Next.js and React] --> API[FastAPI session and role checks]
 API --> DB[(PostgreSQL and pgvector)]
 API --> Store[Private local file storage]
 Worker[Persistent Python worker] --> DB
 Worker --> Store
 DB --> Retrieval[Scoped lexical and vector retrieval]
 Retrieval --> Assistant[Offline extractive assistant]
 Assistant --> API
```

Next.js 15.5.29, React 19.3.1 and TypeScript 5.8.3 provide the web UI. FastAPI 0.168.0, Pydantic 2.14.4, SQLAlchemy 2.1.10 and Psycopg 3.3.10 provide the API and data layer. The checked native cluster uses PostgreSQL 16.15 and pgvector 0.8.6. Python and JavaScript dependencies are pinned in services/api/requirements.txt and apps/web/package.json.

Argon2 passwords, expiring hashed session tokens, server-side membership checks and tenant and patient predicates guard requests. Review decisions and citation checks bind answers to approved source pages. Imports require a validated preview and explicit confirmation. Local storage and demo accounts are intended for loopback use. See SECURITY.md and THREAT_MODEL.md for remaining risks.

## Current acceptance

| Area | Decision and evidence |
| --- | --- |
| M0 native foundation | PASS per prior local milestone report |
| M1 patient and review workflow | PASS per prior local milestone report |
| M2 cited assistant | PASS per prior local milestone report |
| M3 FHIR, summary and evaluation | PASS for local scope, commit b8dfe95 |
| M4 portfolio release | PARTIAL PASS. Several mandatory M4 deliverables are absent |
| Public deployment, hosted CI, live AI | NOT EXECUTED |

The API and web ready endpoints returned ready. Alembic reported revision 004 as head. The last full `python dev.py test` run passed two portable checks, 27 backend tests, Ruff, Biome, TypeScript and the Next production build. Both M3 browser suites passed against the isolated interview database, which was reset afterward. The original database was preserved.

## Evaluation

The historical 50-case offline fixture-selected run reported 50/50 case agreement, 36/36 recall, 36/49 precision and 32/32 valid citations. On the existing 24-case challenge dataset, PostgreSQL keyword, vector and hybrid retrieval at k=6 yielded respectively 23/24, 24/24 and 24/24 case agreement. Recall was 18/18 for each. Precision was 18/22, 18/60 and 18/22. Keyword produced two unsupported claims in 18 claims. See EVALUATION_REPORT.md for definitions, latency and failure analysis. These synthetic development checks are not clinical accuracy or independent held-out validation. Live inference has no measured result.

## Decisions and limitations

The local worker and private files require persistent processes and storage. The embedding column is fixed to 256 dimensions. Different model profiles trigger reindexing, while the database schema rejects other dimensions. The offline extraction depends on labeled synthetic text. OCR, general FHIR conformance, clinical validation, public abuse controls, backups and deployment security have not been verified. The shared demo password is unsuitable for public access.

## Presentation outline

- 90 seconds for a founder. Show a synthetic document, its review correction, a cited answer and safe abstention.
- Five minutes for a product demonstration. Add Patient 360, approved facts, summary review and FHIR export.
- Ten minutes for a product presentation. Add the evaluation dashboard, operations and explicit limitations.
- Twenty minutes for an engineering presentation or CTO interview. Walk through membership checks, PostgreSQL jobs, page citations, retrieval query, versioned review, tests and the threat model.
- For a GitHub case study or resume, describe an independently built synthetic multi-tenant prototype. Quote measured offline results with their dataset and sample size. Make no claims about users, outcomes or production adoption.

Run `python dev.py demo-start` on the configured native workstation after `demo-init` and a frontend build. The local URLs are http://127.0.0.1:3000 and http://127.0.0.1:8000/docs. No public URL exists. See README.md, DEMO.md and DEPLOYMENT.md for reproduction. Only the marked isolated demo database may be reset with the documented confirmation flag.
