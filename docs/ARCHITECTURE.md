# Native system architecture

See [the self-contained release report](M4_RELEASE_REPORT.md) for the current verification decision. Next.js calls the FastAPI API using a session cookie. A persistent Python worker processes document and index jobs in PostgreSQL. Private local storage holds source files. Retrieval applies tenant, patient, approval, document version and index profile predicates. The app is verified locally on loopback only.

```mermaid
flowchart LR
  UI[Next.js workspace] --> Session[FastAPI membership and role checks]
  Session --> F[FHIR validation and confirmation]
  Session --> S[Summary draft and review]
  Session --> A[Admin reports]
  F --> DB[(Local PostgreSQL)]
  DB -->|Approved evidence| S
  S -->|Versions| DB
  A -->|Rollback fixtures| R[Offline RAG]
  A -->|Persist results and read operations| DB
```

The native worker continues indexing approved documents. Imports never enqueue unreviewed resources as assistant evidence.

# Native M1 architecture

```text
Edge -> Next.js :3000 -> FastAPI :8000 -> PostgreSQL + vector
                              |                    ^
                              v                    |
                        private blobs <- Python job worker -> parser subprocess
```

The modular API authenticates membership per request. The Next.js proxy forwards same-origin cookies. A document and its first job are committed together. LocalStorage uses generated UUIDs beneath .local/blobs. The database stores the hash, reference and metadata. There is no public file mount.

The native launcher starts the API, web application and one worker. PostgreSQL SKIP LOCKED serializes claims across workers. Each committed claim becomes processing before parsing. The worker verifies the hash, runs a time-limited parser, then stores pages, a typed draft and the final job status in one transaction. Stalled claims older than two minutes fail on the next worker scan. Review locks the document, verifies version, source and membership, and commits the decision with an audit event. Read-only views expose approved facts.

Settings and profile are read-only. Storage is host-local. Hosting would require shared private storage and independently supervised workers.

## M2 evidence flow

```mermaid
flowchart LR
  Review[Approved decision] --> Queue[PostgreSQL evidence index]
  Queue --> Worker[Native worker]
  Worker --> Chunks[Versioned chunks and pgvector]
  Browser --> API[FastAPI membership check]
  API --> Scope[Tenant and patient scope]
  Scope --> Chunks
  Chunks --> Rank[Scoped retrieval and fusion]
  Rank --> Facts[Approved fact candidates]
  Facts --> Model[Constrained selection]
  Model --> Verify[Verify against current pages]
  Verify --> Turns[Private turns and audit metadata]
  Turns --> Browser
```

The worker checks ingestion and indexing on each cycle. One row lock protects an indexing transaction. Document approvals enqueue work automatically. Queries are synchronous and connections remain occupied during optional external model calls. This trade-off suits a small local demo. Isolate provider calls and implement admission control before scaling.
