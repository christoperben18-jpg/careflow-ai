# AI Operations

As an admin open an assistant answer's execution details, then find its request ID under AI Operations. Filter by UTC date, operation, provider, model or status. Aggregates use the signed-in tenant's persisted assistant turns and summary generations. Review changes do not create new model calls. The recent list is capped at 50. Document indexing and retries reflect the current tenant snapshot independently of request filters.

Inspect status, failure categories, model mix, latency, retrieval and generation times, retrieved chunks and citations. Missing measurements, token usage or prices are unavailable. Offline runs cannot estimate live cost. No raw question, source body or key is required in this view. Requests rejected before persistence are outside these counts. This is a local database view without distributed tracing or alerting.

[Operations screenshot](screenshots/operations.png)
