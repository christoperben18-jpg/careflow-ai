# Deployment status

Public deployment is NOT EXECUTED. The existing native `python dev.py start` workflow is locally verified. A hosting provider, managed database, durable private storage, TLS, backups, restore drill, separate production credentials and worker process supervision have not been verified. The API's APP_ENV guard intentionally refuses a production setting with the demo configuration. Do not treat a successful local build as a production-mode startup.

Keep APP_ENV=local, AI_PROVIDER=mock and RAG_PROVIDER=offline. Run python dev.py migrate and python dev.py init for an existing installation before startup. Revision 004 is additive. API startup refuses APP_ENV outside local and test. No public deployment is supported.

# Native development

Windows 10 x64 was tested with Python 3.13.5, Node 24.18.1 and npm 12.0.2. If missing, install prerequisites with permission, then reopen VS Code.

```powershell
winget install --id Python.Python.3.13 -e
winget install --id OpenJS.NodeJS.LTS -e --version 24.18.1
python -V
node -v
npm.cmd -v
python dev.py install-db
python dev.py setup
python dev.py init
python dev.py start
```

install-db downloads a SHA-256 checked micromamba bootstrap and installs PostgreSQL 16.15 and pgvector 0.8.6 under .local/pg. It does not register a service. Existing native installs can instead provide initdb and pg_ctl on PATH with vector installed. Linux CI installs postgresql-16 and postgresql-16-pgvector and adds /usr/lib/postgresql/16/bin to PATH. Run as an ordinary user.

For a pre-existing local or managed database set DATABASE_URL in root .env after setup. Use a dedicated empty synthetic database with vector enabled by its administrator and schema creation privileges. Remote connections require sslmode=verify-full and a trusted CA. Encode special characters in the URL. This skips local provisioning. Confirm costs before using managed services. No hosted service was tested.

Individual commands use python dev.py followed by check (database and extension), migrate (Alembic upgrade head), seed (insert missing fixtures), api (reload), web, health, or stop-db (project cluster only). init runs provisioning, verification, migration and seed. start adds both servers and the worker. Run python dev.py worker separately only for split startup. Back up .local/blobs with PostgreSQL. Revision 002 is additive. When using DATABASE_URL, provide a separate TEST_DATABASE_URL with vector enabled for python dev.py test. Default PGHOST is 127.0.0.1, PGPORT 55432, PGUSER and PGDATABASE careflow. Keep the port stable. Check .local/postgres.log for startup errors and ports 3000, 8000 and 55432 for conflicts. Use the same Windows account for all commands.

Back up the database and matching secrets before migrations. Restore a matching backup and code revision for rollback. Downgrade 001 drops identity tables. The retained container files are optional deployment examples only and untested. Production would need isolated credentials, managed secrets, TLS and a separate deployment review.

## M2 operations

Keep AI_PROVIDER=mock and RAG_PROVIDER=offline for the default demo. python dev.py start upgrades through 003 and runs the worker. python dev.py index drains pending evidence work once. python dev.py evaluate runs rollback-only offline fixtures against a migrated database. No new package or broker is required. Keep API and worker profiles identical. After changing the profile restart both, wait for counters to converge, inspect GET /documents/{id}/index and request admin reindex if attempts are exhausted. A question sent during indexing can see incomplete coverage. Stop the servers before running python dev.py test.
