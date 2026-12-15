# Portfolio case study

CareFlow AI explores a common document workflow challenge. A patient record may contain several dates, values and sources that require human verification before reuse. This independent synthetic prototype connects upload, persistent processing, review, approved facts, cited retrieval, summaries and FHIR exchange in one tenant-scoped application.

The design uses PostgreSQL jobs and a native worker, page-preserving document chunks, deterministic offline embeddings and a bounded answer selector. Reviewers can correct extracted values, and the assistant checks citations against approved source pages. FHIR imports require preview and confirmation and do not become approved clinical facts automatically. Versioned summaries preserve human decisions.

The measured 50-case development evaluation passed 50 exact cases. A separate 24-case retrieval comparison exposed meaningful differences between keyword, vector and hybrid ranking. These tests measure synthetic fixture behavior only. The main trade-offs are strict evidence gating, local demo simplicity and limited interoperability scope. Future work includes independent evaluation, cleaner demo isolation and operational deployment controls.
