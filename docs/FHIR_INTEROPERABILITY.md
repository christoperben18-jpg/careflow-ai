# FHIR R4 exchange

In FHIR Interoperability select North's Alex Morgan. Inspect the counts and JSON, then download the collection or one resource. The API validates the whole graph before selection, returns application/fhir+json, audits reads and records downloads in integration history.

| Resource | Local mapping |
| --- | --- |
| Patient | Patient UUID, external identifier, family and given name, birth date |
| Encounter | Approved encounter text, document date when present, unknown status and unspecified class |
| Observation | Approved numeric quantity, documented unit, name, effective date and derivedFrom DocumentReference |
| MedicationStatement | Medication text, including any recorded dose, with unknown current status |
| Condition and AllergyIntolerance | Documented text and document date as recordedDate when available |
| DocumentReference | Approved file ID, title, MIME type, document type and creation timestamp. No file bytes |
| Bundle | Collection of resources for exactly one patient |

Field IDs derive from document UUID and field position. Observations and conditions link to a unique encounter in the same document. No code lookup or terminology inference occurs. Numeric conversion may lose trailing zeros or decimal precision. Follow-up text has no dedicated mapping.

## Import a synthetic example

Choose [import.json](../fixtures/synthetic/import.json), acknowledge synthetic data and validate. Check name, identifier, references and counts before confirming. Inspect Sky River and the import event. For a repeat demo use a fresh identifier and Patient ID and update each associated reference. A duplicate returns 409. Never change identifiers to merge an existing record.

Only a standalone Patient or a collection with one Patient and up to 500 total entries is supported. Pydantic schemas in services/api/app/fhir_schema.py reject extra fields, duplicate typed IDs, unsupported resources, invalid dates and dangling or foreign patient, encounter and source references. References are relative. fullUrl uses the reserved CareFlow example base. Canonical JSON is limited to 1 MiB. No remote fetch occurs.

A process-local HMAC ties preview to actor, tenant and normalized content. Revalidate after restart or changes. Confirmation atomically creates demographics, the normalized import payload and audit event. Imported resources retain their IDs for re-export. They remain separate from approved extraction evidence, assistant answers and summaries. Existing patients cannot be updated. The subset is intentionally restrictive. There is no external validator result, general FHIR server, terminology service, EHR connection or certification.

[Workspace screenshot](screenshots/fhir.png)
