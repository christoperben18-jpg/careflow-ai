# Clinical summaries

Select an authorized patient, choose a type and generate a draft. Document mode requires a document ID. Record, encounter, medication, laboratory, follow-up and SOAP views filter approved evidence. The offline extractive generator checks quotes against stored pages and records document, page, field, value, date, position, provider, model and generation time. A missing source cannot be silently replaced. With no usable lines, select a different scope or approve evidence first.

Structured sections flag missing categories and different values for the same dated field. This heuristic can flag repeated measurements and miss contradictions across dates. SOAP is conservative. Objective evidence can be shown while unsupported subjective, assessment and plan sections stay missing. No diagnosis or treatment is generated.

Open each citation and compare the highlighted page. Deselect unwanted claims and save edits. Corrections are limited to selecting supported lines. A reviewer cannot type an unsupported replacement into the summary. Correct source errors through the document workflow and regenerate. Approve or reject with a reason. Each decision appends a version with actor and time. Reload on stale version conflicts. Download history to inspect the original and revisions. Approval leaves the patient record and evidence index unchanged. The same authorized user can generate and approve.

[Draft and evidence](screenshots/summary.png)
