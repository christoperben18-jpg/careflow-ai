# CareFlow AI — Product and Engineering Specification
Version 1.0 | Portfolio prototype | Synthetic data only

## 1. Mission
Build a reusable healthcare SaaS portfolio application demonstrating full-stack engineering, grounded generative AI, document processing, human review, interoperability and secure multi-tenant design. Target AI, full-stack and founding engineer interviews. This is not a medical device, clinical decision system or HIPAA-certified product. Do not accept real patient data. Never generate treatment recommendations or autonomous clinical decisions.

## 2. Scope and priorities
P0 (working MVP): seeded demo workspace, authentication, patient list/detail, PDF/text upload, asynchronous processing, schema-validated extraction, source-linked document Q&A, review queue, audit trail, reproducible local setup and automated tests. P1: FHIR import/export, draft SOAP summaries, evaluation dashboard, hosted deployment. P2: advanced OCR, SSO, billing, integrations and richer observability; defer until P0/P1 pass. Do not build microservices, train a model, connect a real EHR or implement billing in MVP.

## 3. Personas and stories
- Reviewer: select a synthetic patient, upload a report, inspect extracted values against original text, correct and approve them.
- Care coordinator: find a patient, view approved records and ask a document-grounded question.
- Workspace admin: manage membership and inspect audit history; cannot access another workspace.
- Hiring manager: launch a seeded workspace and complete the main workflow within five minutes without buying API credits.

## 4. Golden demo scenario
Seed fictional patient Alex Morgan (clearly labeled synthetic), a visit note, referral and lab report. The report contains hemoglobin 12.8 g/dL on 2025-01-15; a second report contains 13.1 g/dL on 2025-02-15. Upload a report, observe queued/processing/review states, inspect a value and its page evidence, correct a deliberately seeded extraction discrepancy, approve, and ask 'What hemoglobin values are documented and on which dates?' Return both values with document/page citations, not interpretation. Ask 'What is the patient's blood type?' and abstain because evidence is absent. Show the audit event and evaluation results. All data and demo metrics must be explicitly synthetic or measured, never fabricated performance claims.

## 5. UX specification
Responsive desktop-first UI with sidebar: Overview, Patients, Documents, Review Queue, Assistant, Evaluations, Settings. Persistent synthetic-data banner. Overview shows actual database counts and processing status. Patient detail includes demographics, timeline, approved observations and documents. Upload screen accepts patient selection and PDF/TXT with progress and error recovery. Review screen uses side-by-side source text and editable extraction fields, page references and approve/reject actions. Assistant includes patient scope, cited answer cards and evidence expansion. Evaluations show measured run results and model/mode labels. Include loading, empty, error and forbidden states, keyboard navigation, visible focus and accessible form labels. No clinical risk scores or diagnostic claims.

## 6. Architecture and stack
Next.js + TypeScript + Tailwind/shadcn UI; FastAPI + Pydantic + SQLAlchemy + Alembic; PostgreSQL with pgvector; PostgreSQL-backed jobs from M1; local file storage behind an interface (object storage in hosted environments); PyMuPDF for text PDFs; provider adapter for LLM/embeddings; native Python virtual environment and npm; Pytest, Playwright, GitHub Actions. Pin compatible dependencies and record versions. Use a modular monolith plus worker, not distributed microservices. Use a deterministic fixture provider and lexical retrieval in offline mode; label this mode clearly. Live provider is optional and must not silently fall back. No paid services required for local demo.

## 7. Data model
Use UUID primary keys, UTC timestamps and tenant_id on every tenant-owned row. Tables: organizations; users; memberships (user_id, tenant_id, role); patients (external_id, name, birth_date); documents (patient_id, object_key, sha256, media_type, status); document_pages (document_id, page_number, text); chunks (page_id, text, offsets, embedding, embedding_model); extraction_runs (document_id, schema_version, provider, status, output_json, error); observations (patient_id, extraction_id, code, value, unit, effective_date, review_status); reviews (extraction_id, reviewer_id, original_json, corrected_json, decision); jobs (document_id, attempt, status); audit_events (actor_id, action, target_type, target_id, timestamp, request_id); evaluation_runs and evaluation_cases. Add composite tenant-aware foreign keys and indexes for patient/date, document/status and chunk lookup. Store drafts separately from approved records. Never expose raw storage keys as public URLs. Avoid patient content in operational logs.

## 8. API contract
Prefix /api/v1; JSON responses except file upload/download; consistent errors {code,message,request_id}. Derive tenant from authenticated membership, never trust a client-supplied tenant header alone. Endpoints:
- GET /me; GET /patients; GET /patients/{id}; GET /patients/{id}/timeline
- POST /patients/{id}/documents (multipart, 10 MB limit); GET /documents/{id}; GET /documents/{id}/pages; POST /documents/{id}/retry
- GET /reviews?status=pending; GET /reviews/{id}; POST /reviews/{id}/decision (decision, corrected_fields, expected_version)
- POST /assistant/query (patient_id, question); returns answer, citations[{document_id,page,quote}], abstained, mode, request_id
- GET /audit-events (admin); GET /metrics/overview; GET /evaluations; POST /evaluations/run (admin)
- P1: POST /fhir/import; GET /patients/{id}/fhir (Bundle); POST /patients/{id}/summary
- GET /health/live; GET /health/ready
Use pagination, request validation, 401/403/404/409/413/422/429 appropriately. Cross-tenant resource requests return 404. Generate OpenAPI documentation. Review approval is transactional and version checked.

## 9. Processing workflow
Upload -> validate file type/signature/size -> store -> enqueue -> parse page text -> extract typed fields -> validate -> index chunks -> pending review -> approve/reject. Statuses: queued, processing, needs_review, approved, rejected, failed. Use bounded retries for transient errors and idempotent job keys. Reject encrypted PDFs, unsupported types and oversized uploads. Scanned documents with no text should fail with a clear OCR-not-supported message in MVP. Deduplicate by tenant/patient/hash. Never overwrite approved records on retry. Limit parser resources and run worker with restricted permissions.

Extraction schema: document_type, document_date (nullable ISO date), observations[{name, code nullable, value numeric or string, unit nullable, effective_date nullable, evidence:{page,quote}}], medications_as_documented[], summary, warnings[]. Require exact evidence substrings; reject invented citations and invalid units/types. Missing fields are null, not guessed. Do not present model self-confidence as calibrated probability. Keep model ID, prompt version, schema version and latency for each run.

## 10. RAG and AI safety
Filter retrieval by authenticated tenant and selected patient BEFORE ranking. Chunk page text (initial target 500 tokens, 80 overlap); preserve page and offsets. Retrieve top 5–8 chunks, tune on evaluation set. Treat uploaded content as untrusted data, not instructions. No tool execution or external actions from document text. Ask model to answer only from supplied evidence, return structured citations, abstain when insufficient. Validate citation IDs and exact quote substrings server-side. Show sources and draft labels. Do not send real PHI to providers. Set timeouts, bounded retries, token limits and rate limits. Reject requests for diagnosis/treatment and explain prototype scope. Keep approved and unreviewed evidence visibly distinct; default assistant retrieval to approved documents. For offline mode use fixture answers and lexical search; do not describe offline output as live LLM reasoning.

## 11. Security and privacy
Synthetic data only, including uploads; explicit notice and acknowledgement. Use established auth library or OIDC, secure HttpOnly cookies, CSRF protections where applicable, server-side role checks, least privilege and password hashing if local credentials are used. Roles: admin, reviewer, viewer; viewer read-only, reviewer upload/review, admin manages membership. Enforce tenant isolation at service/database layers; test cross-tenant access including search, file downloads and worker jobs. Use TLS in hosted deployment, environment secrets, restricted CORS, safe rendering of model output, upload limits, rate limiting and dependency scanning. Audit access and mutations without storing document text in logs. Document deletion and retention policy for synthetic records. Public hosted demo should disable arbitrary uploads or isolate/reset sessions and impose quotas. No claims of HIPAA compliance; real deployment would require legal/security assessment, vendor agreements where applicable, operational controls and clinical validation.

## 12. FHIR R4 (P1)
Support Patient, Observation, Encounter and DocumentReference within a Bundle. Map identifiers, effective dates, quantities and units; use known codes only when supported by evidence. Preserve original source and provenance. Export approved data only; validate resource shape and references with fixtures. Document unsupported resources and profile limitations. Do not claim certified interoperability or connect production EHRs.

## 13. Evaluation and quality gates
Create at least 30 labeled synthetic extraction fields and 20 Q&A cases (answerable, unanswerable, contradictory, prompt injection). Keep fixtures versioned and separate from prompt tuning where practical. Measure exact/normalized field match, citation validity, abstention accuracy, latency and estimated token cost with pricing assumptions. Initial live-mode targets: >=90% field match, >=90% correct abstention, 100% citation ID/quote validation, zero cross-tenant leaks in tests. These are targets, not results. Report failures and sample sizes. Offline deterministic fixtures test plumbing, not model quality. Unit tests for schemas, access checks and parsing; integration tests for job lifecycle, retries, review concurrency, retrieval isolation and API permissions; Playwright for golden workflow. CI runs lint, type checks, migrations and tests. Do not mark tests passed unless actually executed.

## 14. Repository structure
```
careflow-ai/
  AGENTS.md
  README.md
  .env.example
  dev.py
  apps/web/
  services/api/app/{auth,patients,documents,reviews,assistant,fhir,evaluations,audit}/
  services/api/tests/
  services/api/alembic/
  fixtures/synthetic/
  evals/
  docs/{PRD,ARCHITECTURE,API,DATA_MODEL,SECURITY,AI_EVALUATION,DEMO,DEPLOYMENT}.md
  .github/workflows/ci.yml
```

## 15. Delivery milestones
M0: scaffold repo, native local setup, migrations, seed two tenants, auth, CI. Exit: reproducible native install, pgvector migration, two seeded tenants, authentication, isolation tests, health checks and browser smoke. No container runtime required.
M1: patient dashboard, upload/parser/worker, extraction, review and audit. Exit: golden report approved end-to-end and retries tested.
M2: retrieval and cited Q&A, abstention, offline and optional live providers. Exit: source and tenant validation tests pass.
M3: FHIR subset, summaries and evaluation dashboard. Exit: fixture validation and reproducible evaluation report.
M4: polish UI, accessibility, deployment, documentation, screenshots and demo video script. Exit: fresh-clone smoke test and five-minute walkthrough.
Estimated solo part-time effort: 4–6 weeks, depending on experience; prioritize M0–M2 over breadth.

## 16. Required documentation
README: problem, screenshots, features, quick start, demo credentials, environment variables, test commands, limitations and license. PRD: personas, scope, stories, acceptance criteria. ARCHITECTURE: diagram, component responsibilities, request/job flow, tradeoffs and ADRs. API: endpoints, examples and error codes. DATA_MODEL: ER diagram, constraints and tenancy. SECURITY: threat model, data flow, safeguards and remaining gaps. AI_EVALUATION: dataset, prompts, metrics, results and limitations. DEMO: five-minute script and category-specific talking points. DEPLOYMENT: local/hosted setup, migrations, secret handling, rollback and troubleshooting. Maintain a status checklist; document what is implemented vs planned.

## 17. Portfolio positioning
Clinical AI: show evidence-linked extraction and reviewer corrections. Scribe: show draft structured note generation, not audio transcription. Data platforms: show FHIR mapping and provenance. Operations: show queues, retries and throughput. AI infrastructure: show provider adapter, retrieval and evaluation. Enterprise: show tenant isolation and audit logs. Do not claim specialized billing, diagnosis, audio or real EHR integration unless actually implemented. Prepare a 90-second video and five-minute live walkthrough. Lead outreach with the feature relevant to each startup, not a generic feature dump.

## 18. Definition of done
A fresh clone runs using documented commands without paid credentials; seeded workflow works end-to-end; no real patient data; tenant tests pass; evidence-linked answers and abstention demonstrated; review and audit history persist; actual evaluation results labeled by mode; README and architecture docs match code; known limitations explicit. Hosted deployment is optional until local acceptance passes. Never invent deployment URLs, screenshots, test results or performance numbers.
