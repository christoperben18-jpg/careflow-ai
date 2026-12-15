# Technical interview guide

Understand the membership and session checks in services/api/app/main.py and routes.py, the review transaction in workflow.py, the persistent worker and indexing loop, retrieval.py's tenant and patient predicates, and evaluate.py's rollback fixtures. Be prepared to explain why a citation includes document version, page, quote and offset.

1. How does tenant isolation work? Session membership supplies the tenant and patient queries include it.
2. Why use a worker? Extraction and indexing persist as jobs outside an HTTP request.
3. How are duplicate documents handled? Enqueue checks content identity while review preserves versions.
4. What makes an answer grounded? Candidate facts come from approved source pages and citations are revalidated.
5. When does the assistant abstain? Unsupported requests and missing documented evidence produce non-answer statuses.
6. Why compare keyword, vector and hybrid? They rank the same scoped evidence differently and produce different precision.
7. What does the evaluation prove? Exact agreement with synthetic ground truth for the tested cases.
8. What does it leave open? Clinical quality, new language, live provider behavior and deployment security.
9. What FHIR subset is implemented? Patient plus seven mapped resource types in a single-patient collection.
10. Why require import preview? It confirms normalized content before creating a new patient and audit event.
11. How do summaries avoid unsupported edits? Reviewers select cited lines and revisions preserve the draft.
12. Why is public launch blocked? Shared demo credentials, persistent storage and stronger abuse controls need work.

Use the [release report](M4_RELEASE_REPORT.md) for actual versions, test counts and the presentation outline.
