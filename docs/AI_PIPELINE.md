# AI pipeline and verification scope

The optional provider is configured through environment variables. The PostgreSQL vector column requires 256 dimensions, and configuration now rejects another setting before indexing. This protects the current schema rather than adding variable dimensions. Live inference was not executed. See [measured offline retrieval](EVALUATION_REPORT.md).

The assistant distinguishes documented medication frequency and dosage from requests for dosing advice. [Structured summaries](CLINICAL_SUMMARIZATION.md) read approved fields and pages directly. [Evaluation](AI_EVALUATION.md) uses isolated rollback fixtures. [Operations](AI_OBSERVABILITY.md) reports persisted metadata.

# M1 offline document processing

AI_PROVIDER defaults to mock. No API credits or live inference are used. The provider protocol retains a fixed OpenAI connectivity probe using OPENAI_MODEL and OPENAI_API_KEY. Live document processing is disabled and fails explicitly. Keep mock enabled for the native demo.

Accepted inputs are synthetic UTF-8 TXT or text PDFs up to 10 MiB. PDF parsing uses PyMuPDF with a 15-second child process timeout, 50 pages and 500,000 extracted characters. Encrypted, scanned or empty pages fail. The renderer shows text only.

The label-parser-v1 fixture recognizes Patient, Type, Date (ISO), Encounter, Medication, Allergy, Condition and Follow-up lines separated by a colon. Supported document labels are Visit note, Intake form, Referral letter, Laboratory report and Discharge summary. Observation syntax is illustrated by Hemoglobin: 12.8 g/dL. Supported units are g/dL, mg/dL, mmHg, %, bpm and kg. Unmapped lines raise warnings. Missing fields are absent or null. There is no free-text clinical interpretation. Document instructions are never executed.

Pydantic validates typed facts. Each includes the original page and line. The designated golden template and January seed deliberately substitute 12.3 for the documented 12.8. This is a demonstration error. Approval re-parses saved text and requires every submitted fact to equal the canonical source value. Mismatched patient identifiers block approval. Rejection requires a reason. There is no measured model accuracy. Live M1 extraction remains disabled.

## M2 retrieval and constrained answers

M1 parsing and review stay offline. RAG_PROVIDER selects the assistant independently. The native worker claims one approved document at a time and retries failed indexing up to three times. Chunking uses windows of 500 whitespace tokens by default, with long runs split every 64 characters. Prefer a newline in the second half, retain up to 80 tokens of overlap and never cross a page boundary. Source offsets are preserved, embedding whitespace is normalized and chunks are identified by versioned UUIDs derived from document, span, digest and configuration. CHUNK_SIZE accepts 20–750. CHUNK_OVERLAP must be smaller. The profile includes both, provider, embedding model, dimensions and algorithm revision. A changed profile excludes old vectors and queues rebuilding.

The offline encoder hashes case-folded word features into 256 signed bins. It is deterministic lexical feature hashing. It cannot demonstrate learned semantic similarity. OpenAI mode requests 256 dimensions from the configured compatible embedding model, checks returned model, indices, dimensions and finite nonzero vectors, and batches up to 16 chunks. The stored profile and model must match for a hit.

Membership and patient scope, approval, version, index readiness and optional document type precede ranking. PostgreSQL cosine distance and simple full-text rank are fused by reciprocal rank with constant 60. Each active signal contributes 1/(60+rank). Offline hybrid also requires a keyword match. Vector-only and keyword-only paths can be compared via API. Identical content is deduplicated, preferring the newest duplicate. Context is bounded to 1–8 chunks (default 6), 24,000 source characters and 24 approved candidate facts. No separate reranker. Results and date comparisons refer to the returned scope. A split field or missing same-chunk date may cause abstention.

The intent gate recognizes one supported topic. The generator receives only topic-compatible reviewed excerpts. The deterministic generator selects all candidates. The live generator returns typed indexes using the OpenAI Responses SDK, with no tools, store disabled, a 300-token output cap, a 10-second SDK timeout and two SDK retries including rate limits. Incomplete or malformed selections fail closed. The renderer formats exact quoted lines and same-chunk dates. Multiple values for one label and date trigger a difference warning. Latest encounter is an extractive encounter line, not a clinical summary. A source follow-up uses only the previous turn's revalidated citations. Other questions stand alone.

The verification layer checks retrieved membership, current document and chunk, approved scope, stored text hash, quote, location and version. History is rechecked on read. No confidence score is emitted. Turn metadata captures durations, identifiers, mode, prompt and embedding versions, counts, failures and available token counts. Estimated USD requires all three optional per-million prices and reported generation usage. It covers query generation and query embedding only. There is no cost estimate for bulk indexing.
