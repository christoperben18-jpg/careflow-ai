# M3 decisions

Use a closed R4 collection subset and retain imported content separately to prevent silent merges. Limit summary edits to cited lines. Keep test ground truth in Git and store dashboard results as tenant-scoped JSON for reproducible comparisons. Use synchronous offline runs with a per-tenant advisory lock for the small local suite.

# Decisions
- Use one membership per user to avoid ambiguous tenant selection. Multiple memberships will require explicit selection and authorization before relaxing uniqueness.
- Store opaque sessions server-side to support immediate revocation. Use a same-origin proxy to avoid credentialed cross-origin configuration.
- Keep SQL migrations explicit and test the portable constraints separately. PostgreSQL remains authoritative.
- Use a small native form with Tailwind until shared UI components are needed. No shadcn components yet.
- Native development uses an isolated project cluster with a separate bootstrap account. This avoids a system service and keeps real PostgreSQL constraint and vector behavior. The trade-off is a larger first download and a Windows-specific bootstrap. Existing installations and dedicated managed URLs remain options.
- M1 uses a persistent PostgreSQL job table and one polling worker. Document status represents review queue membership. Views prevent a second mutable copy of approved data. Revisit a separate broker only if measured workload requires it.
- The optional deployment example is outside local acceptance. Hosted storage, job supervision, secrets and access boundaries require separate evaluation.

- M2 uses exact vector distance within a materialized patient scope to avoid approximate search dropping authorized candidates. The HNSW and GIN indexes are available for later benchmarking. The current bounded demo does not claim index acceleration.
- Use a selection-only generation contract and deterministic rendering. This sacrifices open-ended synthesis to keep every line linked to an approved field. Regeneration is unnecessary when invalid references can fail closed.
- One private turn stores both messages and operational metadata, avoiding extra joins and keeping citation checks close to replay. History only contributes previous verified citations when explicitly requested.
