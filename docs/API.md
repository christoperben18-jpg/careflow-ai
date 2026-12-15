# M3 endpoints

Financial Intelligence adds `GET /patients/{p}/benefits/{d}` for a source-linked draft or reviewed estimate, and `POST /patients/{p}/benefits/{d}/review` with `expected_version` and the five reviewed values. These endpoints use the existing session, role and patient scope. See [the documented assumptions](FINANCIAL_INTELLIGENCE.md).

See [OpenAPI](http://127.0.0.1:8000/docs) for request models. Prefix paths with /api/v1. Authenticated read access is tenant scoped. POST requires admin or reviewer and X-CareFlow set to 1. Evaluation and operational routes require admin for all methods.

| Method and path | Contract |
| --- | --- |
| GET /patients/{p}/fhir | Optional resource=Observation/{id} selects one entry. download=true records an export. Returns application/fhir+json |
| POST /fhir/import | Send resource and synthetic=true. Repeat with confirm=true and returned digest. Changed or duplicate imports return 409 |
| GET /fhir/history | Latest 50 integration events |
| POST /patients/{p}/summary | kind and optional document_id. See [summary types](CLINICAL_SUMMARIZATION.md) |
| GET /patients/{p}/summaries and GET /summaries/{key} | List and version history |
| POST /summaries/{key}/review | expected_version, action edited/approved/rejected, retained positions for edits or reason for rejection |
| POST /evaluations/run | dataset all/offline/challenge, provider offline, k 1–8, method fixture/keyword/vector/hybrid |
| GET /evaluations and GET /evaluations/{key} | Latest 50 runs and detailed report |
| GET /metrics/ai | Optional start, end, operation, status, model and provider filters |

# HTTP contract
Under /api/v1 send POST /login with X-CareFlow set to 1 and JSON containing email and password. Keep the response cookie. GET /me returns email, tenant_id, name and role. GET /organizations/{tenant_id} returns id and name to the local admin. POST /logout requires the same custom header and invalidates the session.

GET /health/live checks the process. GET /health/ready checks database access and at least two seeded tenants. Example request in PowerShell is `Invoke-RestMethod http://localhost:8000/api/v1/health/live`.

Handled errors include code, message and request_id. Expect 401 for authentication, 403 for role or missing header, 404 for foreign workspace, 422 for invalid input and 503 for database unavailability. See /openapi.json on port 8000.

## M1 routes

All paths below use /api/v1 and a membership cookie. POST requires X-CareFlow set to 1 plus admin or reviewer membership. Lists return items and total. Set page (starting at 1) and limit (1 through 100).

- GET /metrics/overview returns counts, recent documents, activity and extraction type counts.
- GET /patients supports q, sort (name, newest, oldest) and pending. POST /patients accepts first_name, last_name, external_id, birth_date, optional demographic and contact, plus synthetic set to true. Contacts use example.test.
- GET /patients/{id} includes approved fields with document references. GET /patients/{id}/timeline returns paginated events.
- POST /patients/{id}/documents accepts multipart file and synthetic=true. GET /documents filters by patient_id and status. GET /documents/{id} includes jobs, pages, extraction and decision. Append /file for a protected attachment or /pages for text. POST /documents/{id}/retry queues a failed attempt up to three total.
- GET /reviews supports status pending, approved or rejected. GET /reviews/{id} uses the document ID. POST /reviews/{id}/decision accepts the current version, approved or rejected, corrections indexed by zero-based field position and a reason for rejection.
- GET /audit-events returns admin-only activity.

Golden decision example for the supplied TXT fixture

```json
{"decision":"approved","expected_version":1,"corrected_fields":{"4":"12.8"}}
```

Foreign resources return 404, forbidden operations 403, duplicates or stale versions 409, oversize files 413, incompatible types 415 and invalid decisions 422.

## M2 routes under /api/v1

Existing session and X-CareFlow header requirements apply. Reviewers and admins can submit questions. Foreign tenant, patient or owner references return 404.

| Method and path | Behavior |
|---|---|
| POST /assistant/conversations | Start a private conversation with patient_id |
| GET /assistant/conversations?patient_id=UUID | Newest 50 active threads, mode and index counts |
| GET /assistant/conversations/{id} | Newest 20 turns in chronological order |
| POST /assistant/conversations/{id}/archive | Hide from history and prevent further turns |
| POST /assistant/query | Ask a question, creating a conversation if omitted |
| GET /assistant/evidence/{chunk_id}?patient_id=UUID | Current authorized excerpt, document, page and start offset |
| GET /documents/{id}/index | Document eligibility, profile, attempts and failure class |
| POST /documents/{id}/reindex | Admin queues an approved document again |
| GET /assistant/operations | Last 50 tenant requests with operational metadata for admins |

```json
{"patient_id":"<patient UUID>","question":"What allergies are recorded?","method":"hybrid","top_k":6}
```

Optional conversation_id and document_type constrain the request. Methods are vector, keyword and hybrid. The question is 2–400 characters and top_k is 1–8. Answer statuses are answered, insufficient_evidence, unsupported_request and processing_failure. A validated response contains answer, status, abstained, reason, citations, warnings, mode, model, usage, duration_ms, request_id and conversation_id. Citation offsets are zero-based Unicode character positions in the original page. Rate limit is 30 turns per membership per minute. See /docs for schemas.
