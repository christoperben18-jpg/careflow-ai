# M4 handover — PARTIAL PASS

Financial Intelligence extension on 2026-12-14 adds revisions 005 and 006, a patient-matched synthetic benefits parser, versioned human review, source lines and a deterministic illustrative estimate. The complete local suite passed 29 backend tests, two portable checks, Ruff, Biome, TypeScript and the production build. Native Edge verified upload, review, $2,000 patient and $6,000 insurer example outputs. A mismatched patient statement is rejected. The extension does not establish actual insurance coverage or pricing accuracy.

Interview demo verification on 2026-12-14 added an isolated `careflow_interview_demo` database and guarded reset. The original database was preserved. Both native Edge regression scripts passed on the isolated database, then the marked demo database was reset. A production Next.js build was started with the demo API and worker, and a 16-screen 1440×1000 capture passed the complete scripted presentation path. The capture left one synthetic interview upload, a grounded answer and abstention, a summary draft and one offline evaluation run. Health returned ready for API and web. `python dev.py test` passed 27 backend tests, two portable checks, Ruff, Biome, TypeScript and the production build. The interview demo is locally ready. Broader M4 acceptance remains partial because independent held-out evaluation, live provider inference and public deployment are unverified.

Verification on 2026-12-14 found a healthy native app, PostgreSQL revision 004 at head, 27 passing backend tests in the most recent full suite, and clean local dependency audits. The existing challenge dataset was compared using PostgreSQL keyword, vector and hybrid retrieval. See [release report](M4_RELEASE_REPORT.md). The current M4 work is incomplete against its original acceptance list. Independent held-out evaluation, live AI and public deployment remain outstanding. No paid model calls were made. The local M3 checkpoint is b8dfe95. The interview demo has a local checkpoint.

The requested local M3 checkpoint is commit b8dfe95. M4 has a first measured PostgreSQL retrieval comparison in [EVALUATION_REPORT.md](EVALUATION_REPORT.md) and a small provider configuration and numeric-display correction. Live inference, independent held-out evaluation, deployment verification and public hosting remain open. No public deployment or hosted CI run has occurred. This status does not mark M4 accepted.

# M3 acceptance — PASS for implemented local scope

Revision 004 is at Alembic head. The native app and database were available at 127.0.0.1 ports 3000, 8000 and 55432. Offline M3 uses synthetic fixtures and no paid calls. The 50-case persisted evaluation had 50/50 exact case agreement, recall 36/36, precision 36/49, citation validity 32/32 and zero observed tenant or patient leaks. See [definitions and results](AI_EVALUATION.md). The earlier 49/50 dosage retrieval failure was fixed and covered by tests.

`python dev.py test` passed 26 backend tests, two portable checks, Ruff, Biome, TypeScript and Next production build. Both `tests/browser.py` and `tests/browser_m3.py` passed on native Edge. The latter covered all five requested workflows. `pip check`, `pip-audit --local` and `npm audit` found no known issues. OpenAPI listed all M3 routes. Four M3 screenshots were captured from the running app. Existing browser tests also refreshed several earlier screenshots.

Acceptance covers FHIR subset mapping, validation, export, import confirmation and history, cited summaries with immutable human review, reproducible persisted offline evaluation, and tenant-scoped operations. Live provider inference, general FHIR conformance, clinical quality, independent held-out evaluation and deployment security remain unverified. No M4 work or remote push occurred.

# M2 native acceptance - PASS locally, offline

M1 checkpoint 4cdc5e9. Migration 003 at head. Final native check showed 32 ready approved documents after two end-to-end test uploads. No remote push. M3 awaits explicit approval.

- python dev.py test passed 21 pytest cases, two portable checks, Ruff, Biome, TypeScript and the Next production build.
- python dev.py evaluate passed 26/26 development cases with 18/18 relevant hits, 18/27 retrieval precision, 16/16 valid citations, 16/16 supported citations and zero observed cross-scope chunks. See AI_EVALUATION.md for methodology.
- python dev.py start and health verified ports 3000 and 8000. PostgreSQL 16.15, pgvector 0.8.6. Edge tests/browser.py passed twice including new approval indexing, both dates, a highlighted link to the uploaded source, missing evidence, history after reload, admin operations, audit and South viewer regression.
- Live model contracts were exercised with test doubles only. No paid calls. No hosted CI run. Offline mode uses labeled facts, bounded retrieval and deterministic matching. Clinical interpretation, OCR and M3 features are outside scope.

# M1 historical acceptance - PASS locally

M0 was approved. Migration 002 is at head on the existing local cluster. PostgreSQL 16.15 and vector 0.8.6 verified. Startup uses python dev.py start. The API, Next.js and worker were left running.

## Verified
- Seed repeated across restarts. 24 synthetic patients and 52 baseline documents. Each tenant starts with 14 approved, 10 pending and 2 rejected. Two browser uploads added two approved North documents. Final database check showed North 28 and South 26.
- python dev.py test ran 2 portable checks, 15 pytest cases, Ruff, Biome, TypeScript and production build successfully. A separate local careflow_testing database isolates integration writes.
- Tests cover authentication, role restrictions, both directions of foreign resource access, private storage, pagination validation, duplicate and invalid uploads, PDF text and scanned-page rejection, source verification, identifier mismatch, retry limits, concurrent decisions and preservation of drafts.
- python dev.py health returned ready on both ports. Edge Playwright passed login and refresh, all seven navigation destinations, Alex Morgan selection, actual TXT upload, worker extraction, 12.3 to 12.8 correction, approval and audit inspection. Viewer session and logout passed. See screenshots/overview.png, patient.png, review.png and audit.png.
- Fixed SQLAlchemy row serialization and stale hash navigation after logout. pip check passed. pip-audit and npm audit reported no known vulnerabilities.

## Limits
The offline provider recognizes labeled fixtures. It does not interpret arbitrary prose. OCR, live document AI, retrieval, Q&A, evaluation and interoperability await later milestones. Organization and profile settings are read-only. Tests used desktop Edge locally. Hosted CI, managed PostgreSQL, mobile browser behavior and hostile-file resistance have not been verified. No clinical use. M2 awaits approval.

# M0 native acceptance — PASS locally

Windows 10 x64, Python 3.13.5, Node 24.18.1, npm 12.0.2. Project-local conda-forge PostgreSQL 16.15 and pgvector 0.8.6. No system installation or paid model use.

- Initialized SCRAM cluster, applied Alembic 001 (head) and seeded North and South. Repeated setup in a separate source directory with fresh .venv, npm ci and a second cluster on port 55433 using the installed database binaries. Migration and seed succeeded. Stopped the second cluster.
- python dev.py test passed two portable schema tests, Ruff, eight initial pytest cases, Biome, TypeScript and Next production build. Added a PostgreSQL vector and foreign key check and reran pytest with nine passing cases. Ruff and pip check passed again.
- Native start verified. Both readiness routes returned true. Swagger returned HTTP 200. Playwright with Edge passed login, session refresh and logout in North and South.
- Fixed Windows password-file handling and pytest temporary-directory permissions, lint findings and Tailwind v3 directive handling. Upgraded pip and overrode nested PostCSS. Repeat pip-audit and npm audit found no known vulnerabilities.
- Native GitHub Actions YAML parsed locally. Hosted execution is unverified. Managed PostgreSQL, retained optional container examples and live provider calls were not exercised. The bootstrap archive hash was checked. Database packages were installed manually with micromamba before wrapping those commands in install-db.
- M0 only. No background jobs, uploads, clinical AI or durable audit history. Await explicit approval for M1.
