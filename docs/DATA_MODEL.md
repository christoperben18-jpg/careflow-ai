# Data model through revision 005

Revision 005 adds `benefit_reviews` with tenant, patient and document foreign keys, reviewer membership, version, reviewed values and source snapshot. It does not alter approved clinical facts.

Revision 006 adds the `benefits_reviewed` document status. Reviewed insurance statements leave the clinical review queue without entering the approved clinical evidence index.

Alembic revision 004 was the M3 head. Revision 005 is an additive benefits review table. The original application database was preserved.

fhir_events records scoped imports with normalized JSON and export metadata. summaries links a generated draft to its patient. summary_versions holds successive content, actors and decisions. evaluation_runs stores dataset identity, configuration, elapsed time and case-level JSON with aggregates. AI Operations reads existing assistant metadata and summary records. See [migration](../services/api/alembic/versions/004_interoperability.py) for keys and constraints.

# PostgreSQL model

001 defines organizations, users, memberships and revocable sessions. A unique user membership establishes a single tenant per account. Session and membership keys must match.

002 adds UUID keys, tenant-aware foreign keys and timestamps.

```text
organizations -> patients -> documents -> jobs (attempts 1..3)
                                     |-> document_pages
                                     |-> extraction_runs -> reviews <- memberships
patients -> audit_events <- memberships (nullable system actor)
reviews -> approved_fields -> encounters / medications / observations
```

MRNs are unique within an organization. SHA-256 is unique per patient and tenant. A document permits one successful extraction and one final decision. Its status and version serve as the review task. Original and corrected JSON remain separate. Clinical projections are SQL views over approved decisions, preserving the extraction and document IDs. Audit target IDs are polymorphic. Tenant, patient and actor references are enforced. Indexes cover patient names, document history/status, queue claims and timeline. No destructive automatic downgrade of 002.

## 003 • assistant

- evidence_indexes records one document version, configuration profile, attempt count, failure class and queued, ready or failed state. Approval and version triggers invalidate prior chunks transactionally. Changes or deletion of existing page text invalidate the document index. No editing or deletion endpoints are introduced.
- chunks records immutable source spans with tenant, patient, document, version, page, zero-based ordinal, character offsets, SHA-256, embedding model and profile, vector(256) and timestamp. Page and document foreign keys cascade invalidation. Composite keys prevent cross-patient associations. Scope, full-text and cosine indexes are present.
- conversations belongs to one membership and patient. ai_turns pairs a question with a validated answer, citations and execution metadata. The turn UUID is the request ID. Archiving hides a conversation and keeps its history. Citation JSON is rechecked against current sources before replay. No prompt or model output is copied into audit events.
- Reindex an approved document after a supported ingestion change. Never mutate approved source text directly. M1 preserves the reviewed version and does not support replacement in place.
