# CareFlow AI

Synthetic healthcare SaaS engineering demonstration built with Next.js, FastAPI, PostgreSQL and pgvector. Reviewers upload synthetic records, correct extracted fields against source pages and approve patient facts. The assistant answers within one patient record using checked citations and abstains when evidence is missing. The app also demonstrates clinical summaries, a defined FHIR R4 subset, offline evaluations and operational metadata.

## Financial Intelligence

The optional [Financial Intelligence workspace](docs/FINANCIAL_INTELLIGENCE.md) uses the document worker and source pages to extract a small, synthetic insurance benefits statement. A reviewer confirms five values before a deterministic illustrative estimate appears. The included fixture produces a $2,000 patient estimate and $6,000 insurer remainder under the stated assumptions. This is a benefits-document demonstration, not a coverage decision or a replacement for a pricing engine. [Verified screenshot](docs/screenshots/financial.png).

## Isolated interview demo

```powershell
python dev.py demo-init
npm.cmd --prefix apps/web run build
python dev.py demo-start
```

Use the private DEMO_PASSWORD in .env for admin@north.test. The launcher selects a separate local `careflow_interview_demo` database and serves the production frontend on http://127.0.0.1:3000. To restore the original synthetic presentation state, stop the demo app and run `python dev.py demo-reset --confirm-careflow-interview-demo`. This command checks the exact database name, loopback host and demo marker before deleting the isolated database. It leaves the original application database intact. See the [timed walkthrough](docs/DEMO.md) and [16-screen capture](docs/screenshots/interview/01-login.png). The capture runs at a consistent 1440×1000 desktop viewport.

**Release status is partial M4, with a locally ready interview demo.** M0–M3 passed their reported local acceptance checks. Independent held-out evaluation, live model verification and hosted deployment remain open. See [release report](docs/M4_RELEASE_REPORT.md), [limitations](docs/KNOWN_LIMITATIONS.md) and [evaluation](docs/EVALUATION_REPORT.md). All examples use synthetic data and are for engineering demonstration only.

The current screenshot collection includes [overview](docs/screenshots/overview.png), [patient](docs/screenshots/patient.png), [review](docs/screenshots/review.png), [assistant](docs/screenshots/assistant.png), [source evidence](docs/screenshots/evidence.png), [summary](docs/screenshots/summary.png), [FHIR](docs/screenshots/fhir.png), [evaluation](docs/screenshots/evaluations.png), [operations](docs/screenshots/operations.png) and [audit](docs/screenshots/audit.png). These were captured during prior browser runs against a database containing test records. They are not a clean canonical final set.

## Native quick start

On a compatible Windows workstation, run `python dev.py install-db`, `python dev.py setup`, and `python dev.py start` from the repository root. Existing installations need only `python dev.py start`. Visit http://127.0.0.1:3000. Use `python dev.py health` for readiness. The API schema is at http://127.0.0.1:8000/docs. Credentials stay in the private root .env. Run `python dev.py test` with app servers stopped and `python dev.py evaluate --dataset challenge --method hybrid --k 6` for synthetic offline scoring.

## M3 demonstration

The native M3 workspace adds FHIR Interoperability, Clinical Summaries, AI Evaluations and AI Operations. Sign in at http://127.0.0.1:3000 using a seeded account and the DEMO_PASSWORD in the private .env. The API and OpenAPI UI are at http://127.0.0.1:8000 and http://127.0.0.1:8000/docs.

For an existing checkout run `python dev.py migrate`, `python dev.py init`, then `python dev.py start`. For a fresh installation follow the Windows setup below first. Run `python dev.py test` with app servers stopped, `python dev.py evaluate --dataset all --k 6 --method fixture` for rollback-only offline scoring, and `.venv\Scripts\python tests/browser_m3.py` after startup. See [walkthrough](docs/DEMO.md), [saved evaluation](docs/AI_EVALUATION.md), [FHIR scope](docs/FHIR_INTEROPERABILITY.md), [summary review](docs/CLINICAL_SUMMARIZATION.md), [operations](docs/AI_OBSERVABILITY.md) and [status](docs/STATUS.md). Screenshots are in docs/screenshots. Live provider inference remains unverified and needs explicit approval for paid calls.

# CareFlow AI

Synthetic healthcare workflow prototype. M1 includes patient workspaces, document upload, offline extraction, evidence review, approval and audit history. The baseline includes 24 patients and 52 documents across two isolated organizations. No clinical use or real patient data. The official development path is native Windows, with no containers, queue service or model account.

## M2 evidence assistant

Choose North admin or reviewer, open Patients, select Alex Morgan and choose Ask assistant. Use the suggested hemoglobin question and open each citation. Ask about blood type to demonstrate abstention. Conversations are private to the signed-in membership and patient. Viewers retain read-only record access.

[Assistant screenshot](docs/screenshots/assistant.png) | [Evidence preview](docs/screenshots/evidence.png) | [Abstention](docs/screenshots/abstention.png)

Revision 003 automatically queues previously approved records. The native worker indexes new approvals. Keep AI_PROVIDER=mock and RAG_PROVIDER=offline for a free local demo. Use `python dev.py index` for a one-off drain and `python dev.py evaluate` for rollback-only synthetic evaluation. [Measured results](docs/AI_EVALUATION.md) and [pipeline](docs/AI_PIPELINE.md).

Optional live mode requires explicit permission to transmit approved synthetic text and incur provider charges. Set RAG_PROVIDER=openai, OPENAI_API_KEY, OPENAI_MODEL (structured Responses support) and OPENAI_EMBEDDING_MODEL (256-dimensional output support) in the private root .env. Keep AI_PROVIDER=mock for M1. Restart both API and worker. Switching modes reindexes approved documents and can incur embedding charges even without questions. Do not mix profiles across processes. See .env.example for optional USD prices per million tokens. No live calls were made during M2 verification.

## Windows PowerShell

Use 64-bit Python 3.13, Node.js 24 with npm and curl.exe. First install needs network access. Run from the project root.

```powershell
python dev.py install-db
python dev.py setup
python dev.py start
```

The first command installs native PostgreSQL and pgvector in .local on Windows x64. Skip it for an existing compatible installation on PATH or a dedicated DATABASE_URL. The second creates .venv, installs dependencies, and generates .env only if absent. Start initializes a private cluster on 127.0.0.1 port 55432, migrates, seeds and runs both web servers. On subsequent launches run only `python dev.py start`. The launcher also starts the PostgreSQL job worker. Keep AI_PROVIDER set to mock. For individual server commands use python dev.py api, web and worker in separate terminals after init. VS Code tasks are available under Run Task.

Use [localhost](http://localhost:3000) in Edge or Chrome. The [API](http://127.0.0.1:8000/api/v1/health/ready) and [Swagger](http://127.0.0.1:8000/docs) listen on port 8000. Use a second terminal to check health and retrieve the local password privately.

```powershell
python dev.py health
Get-Content .env | Select-String '^DEMO_PASSWORD='
```

| Workspace | Email | Role |
|---|---|---|
| North | admin@north.test | Administrator |
| North | reviewer@north.test | Reviewer |
| South | viewer@south.test | Viewer |
| South | admin@south.test | Administrator |

All four use DEMO_PASSWORD. POSTGRES_PASSWORD is the local app role secret. Keep .env and .local private. Editing secrets after initialization does not rotate existing credentials. See [.env.example](.env.example) and [deployment](docs/DEPLOYMENT.md) for options.

## Verification

Run the browser test with servers running. Stop the web and API processes with Ctrl+C before building because Next shares its build directory. Leave PostgreSQL running.

```powershell
.venv\Scripts\python tests/browser.py
# After stopping the frontend and API
python dev.py test
.venv\Scripts\python -m pip check
.venv\Scripts\python -m pip_audit --local
npm.cmd --prefix apps/web audit
python dev.py stop-db
```

The test task runs portable constraints, Ruff, pytest against careflow_testing (or a separate TEST_DATABASE_URL for managed setups), Biome, TypeScript and next build. Use only a dedicated demo database. Audits contact public package advisory services.

[Results](docs/STATUS.md) · [Architecture](docs/ARCHITECTURE.md) · [Demo](docs/DEMO.md) · [Security](docs/SECURITY.md)

## M1 results

15 pytest cases and two portable checks passed. Ruff, Biome, TypeScript and the production build passed. See the [review workspace](docs/screenshots/review.png) and [overview](docs/screenshots/overview.png). Upload [the synthetic fixture](fixtures/synthetic/golden.txt) to Alex Morgan. Live M1 extraction and OCR are unavailable. No license selected.
