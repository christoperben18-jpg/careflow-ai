# Security review and current boundary

The [M4 handover](M4_RELEASE_REPORT.md) found no public deployment verification. The demo must remain on loopback. The API rejects production environment mode because shared seeded credentials are unsuitable. This is a guard, not a production configuration. The current local audits found no known dependency vulnerabilities. See [residual risks](THREAT_MODEL.md).

See [threat model](THREAT_MODEL.md). The API restricts hostnames, rejects oversized or lengthless POST requests and throttles login locally. FHIR imports require a preview digest. Admin-only evaluation and operations routes use the session tenant. Local pip-audit and npm audit returned no known findings at verification. These checks cannot establish security of a deployed system.

# Local trust boundary
Synthetic demo only. Shared demo password means anyone with it can sign in as any seeded role. Argon2 hashes passwords. Random session tokens are stored as SHA-256 digests and expire after one hour. Login clears expired rows. Sign-out deletes the active row. Secure HttpOnly SameSite Strict cookies and a required custom POST header with no CORS permissions limit browser forgery. Tenant headers have no authority.

Only API and web bind host loopback. Protect the local account, .local directory and .env. Database records persist until the operator retires the database. No automatic purge of accounts. Never host this configuration publicly. The native cluster uses a dedicated non-superuser database owner for migrations and API access. Separate runtime privileges, TLS, throttling, tamper-resistant logging and independent user credentials remain open. No compliance or medical suitability claim.

Treat .local/admin as a private bootstrap password. Do not share this project directory with untrusted accounts. Local storage assumes an application-owned root. Only pass tenant IDs from authenticated membership. Uploads require synthetic acknowledgment, a safe filename, compatible extension, MIME type, size and content checks. The application cannot verify whether supplied content is genuinely synthetic. Reviewers and admins may create and review. Viewers are read-only. Server-side tenant predicates and composite foreign keys enforce isolation. Document retrieval requires a session. Patient views, document access, mutations, job outcomes and decisions generate audit rows. The full log is admin-only. Database and blob backups must be protected together. No automatic purge. Parser subprocess time and text limits do not constitute OS sandboxing. Files can remain orphaned after database rollback.

## Assistant trust boundaries

The assistant accepts synthetic questions only. The server checks membership, patient, conversation ownership and archive state independently. The viewer role remains read-only. Requests select a single supported topic. Multiple topics, out-of-scope language, treatment and diagnosis requests, and attempts to bypass controls are rejected. Unrecognized phrasing can also be declined. Missing data never implies a negative finding.

The generator receives a topic and bounded approved quotes, with no tools, raw conversation history, credentials or database connection. The live embedding service, when explicitly enabled, receives normalized approved source chunks. The output channel accepts only candidate indexes. Unexpected choices fail closed. The UI uses escaped text and source highlighting. Pattern checks cannot reliably identify every adversarial or misleading document. Users must verify approved sources and never input real information.

Private question and answer content persists in PostgreSQL. Audit records contain identifiers and actions. Operational views exclude prompts and excerpts. The application does not implement automatic expiration of conversations, tamper-proof storage, enterprise provider controls or a complete clinical safety assessment.
