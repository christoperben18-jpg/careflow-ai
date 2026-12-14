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
