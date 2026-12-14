# M1 offline document processing

AI_PROVIDER defaults to mock. No API credits or live inference are used. The provider protocol retains a fixed OpenAI connectivity probe using OPENAI_MODEL and OPENAI_API_KEY. Live document processing is disabled and fails explicitly. Keep mock enabled for the native demo.

Accepted inputs are synthetic UTF-8 TXT or text PDFs up to 10 MiB. PDF parsing uses PyMuPDF with a 15-second child process timeout, 50 pages and 500,000 extracted characters. Encrypted, scanned or empty pages fail. The renderer shows text only.

The label-parser-v1 fixture recognizes Patient, Type, Date (ISO), Encounter, Medication, Allergy, Condition and Follow-up lines separated by a colon. Supported document labels are Visit note, Intake form, Referral letter, Laboratory report and Discharge summary. Observation syntax is illustrated by Hemoglobin: 12.8 g/dL. Supported units are g/dL, mg/dL, mmHg, %, bpm and kg. Unmapped lines raise warnings. Missing fields are absent or null. There is no free-text clinical interpretation. Document instructions are never executed.

Pydantic validates typed facts. Each includes the original page and line. The designated golden template and January seed deliberately substitute 12.3 for the documented 12.8. This is a demonstration error. Approval re-parses saved text and requires every submitted fact to equal the canonical source value. Mismatched patient identifiers block approval. Rejection requires a reason. There is no measured model accuracy. Retrieval, embeddings, assistant citations and live document AI are deferred.
