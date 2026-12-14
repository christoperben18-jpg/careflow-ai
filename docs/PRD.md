# M3 acceptance scope

Reviewers exchange synthetic single-patient records and approve traceable summaries. Administrators reproduce, compare and export offline evaluations and inspect operational metadata. Acceptance uses [five browser workflows](DEMO.md) and automated isolation checks. External EHR integration and clinical use remain outside scope.

# M1 • synthetic records

An administrator or reviewer finds or creates a synthetic patient, attaches a source, checks a structured draft against page text and accepts or rejects it. Coordinators with viewer access inspect records without changing them. Administrators also inspect organization-wide audit activity. The demo starts at Overview and uses Alex Morgan in North.

Acceptance requires tenant-filtered counts, search and records, private PDF/TXT storage, persistent jobs and bounded retries, reviewed records with provenance, an auditable decision and an end-to-end golden approval. M2 owns document questions and retrieval. No diagnosis or treatment guidance.

## M2

Reviewers and administrators select one synthetic patient, ask supported questions and inspect approved source excerpts. A coordinator without write access can inspect the original record but cannot create assistant turns. Success requires both golden laboratory values with working citations, explicit abstention for blood type, isolated private conversations and reproducible retrieval tests. Advanced evaluations and FHIR remain outside M2.
