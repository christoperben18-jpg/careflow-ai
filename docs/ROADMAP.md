# M3 checkpoint

M3 local scope is implemented and verified. The next approval gate is M4. Before public deployment, the local demo architecture needs independent accounts, transport security, operational storage and monitoring, retention controls, broader clinical validation and external FHIR testing. See [status](STATUS.md).

# Native delivery gates

M0 requires reproducible native installation, PostgreSQL with vector, Alembic, repeatable two-tenant fixtures, sign-in and logout, role and isolation tests, native CI configuration, passing lint and build, readiness and browser smoke. See STATUS.md for measured results.

M0 approved. M1 acceptance requires patient search and creation, protected document upload, persistent jobs and retry tests, source-linked offline drafts, version-checked human review, approved record projections and audit history. M3 covers FHIR, summaries and evaluations. M4 covers hosting, accessibility and portfolio materials.

M1 approved. M2 delivers patient-scoped evidence retrieval, citations, abstention, private history, optional live transport and offline evaluation. M3 remains gated on explicit approval.
