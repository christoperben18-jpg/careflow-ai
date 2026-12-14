# CareFlow AI

Synthetic healthcare workflow prototype. M1 includes patient workspaces, document upload, offline extraction, evidence review, approval and audit history. The baseline includes 24 patients and 52 documents across two isolated organizations. No clinical use or real patient data. The official development path is native Windows, with no containers, queue service or model account.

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

15 pytest cases and two portable checks passed. Ruff, Biome, TypeScript and the production build passed. See the [review workspace](docs/screenshots/review.png) and [overview](docs/screenshots/overview.png). Upload [the synthetic fixture](fixtures/synthetic/golden.txt) to Alex Morgan. Live extraction, OCR and assistant workflows are unavailable. No license selected.
