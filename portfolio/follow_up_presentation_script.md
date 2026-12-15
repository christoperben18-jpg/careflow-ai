# Follow-up presentation script

Use [careflow_follow_up_presentation.pptx](careflow_follow_up_presentation.pptx) for a 10-minute conversation. Keep the local app available for questions. Start it with `python dev.py demo-start` after initializing the isolated demo database and building the frontend.

| Slide | Time | Presenter script |
| --- | --- | --- |
| 1 | 0:00–0:45 | “CareFlow AI is an independent, synthetic healthcare SaaS prototype. I built it to demonstrate a full document workflow, with human verification before facts reach the assistant.” |
| 2 | 0:45–1:45 | “The central problem is provenance. Values across notes and dates can conflict. The patient workspace keeps documents and approved facts together, while preserving their sources.” |
| 3 | 1:45–3:00 | “A native worker processes uploads outside the request. This screenshot shows a deliberately injected 12.3 g/dL draft. The source reads 12.8. I change the draft and approve it. This is a controlled demo fixture, not evidence of a real model’s error rate.” |
| 4 | 3:00–3:50 | “Approval is a data boundary. The original draft and decision remain available. The assistant indexes approved documents and rechecks source quotes before presenting a citation.” |
| 5 | 3:50–5:00 | “The answer returns two documented hemoglobin values with dates. Clicking a citation opens the highlighted page. Asking for blood type produces insufficient evidence because the record has no value for it.” |
| 6 | 5:00–6:00 | “Clinical summaries are drafts with source lines and versioned human decisions. FHIR export maps approved records to a documented R4 subset. I do not claim full FHIR conformance.” |
| 7 | 6:00–7:30 | “I built reproducible offline evaluation into the app. The 50-case fixture-selected development run passed 50 exact cases. The separate 24-case retrieval comparison showed 23 of 24 keyword cases and 24 of 24 vector and hybrid cases. Keyword also produced two unsupported claims among 18 in that comparison. These results are useful for debugging and do not establish clinical performance.” |
| 8 | 7:30–9:00 | “The frontend is Next.js. FastAPI enforces membership, role, tenant and patient scope. PostgreSQL stores records, jobs and pgvector embeddings. A persistent worker handles extraction and indexing. The local demo uses shared accounts, so I would change identity, storage, monitoring and deployment controls before public access.” |
| 9 | 9:00–10:00 | “I can go deeper on the review transaction, retrieval SQL, citation validation, FHIR mapping or test design. Which part is closest to your team’s current work?” |

## Live app handoff

If the audience wants a live demonstration, open the prepared local app at http://127.0.0.1:3000. Follow [the verified five-minute path](../docs/DEMO.md). Keep the synthetic fixture and private password off the shared screen until the login field is ready. The 16 screenshots in [the interview capture](../docs/screenshots/interview/01-login.png) are a fallback if the local service is unavailable.

## Questions to invite

- How do you distinguish a supported answer from a plausible unsupported one?
- Where do tenant and patient checks occur in retrieval?
- How does reindexing respond to an embedding profile change?
- Why keep summary approval separate from the patient’s approved facts?
- What would you require before a public or clinical deployment?
