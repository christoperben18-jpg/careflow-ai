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
