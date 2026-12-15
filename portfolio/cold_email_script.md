# Cold email script

**Subject**  A healthcare document workflow I built

Hi [First name],

I’m reaching out because your team works on [specific product or workflow]. I built CareFlow AI as an independent, synthetic healthcare SaaS demonstration. It connects document ingestion, human correction, approved patient records, cited question answering and a defined FHIR R4 export subset.

The attached five-slide deck shows the workflow and the engineering behind it. In the local demo, a reviewer corrects an intentionally wrong extraction, then the assistant answers with page citations and declines to invent a missing blood type. The offline development evaluation passed 50 of 50 exact fixture cases. That result describes synthetic test behavior, not clinical accuracy.

If this overlaps with problems your team is solving, would you be open to a 20-minute conversation? I can walk through the working app, the PostgreSQL and pgvector retrieval path, and the limits I would address before deployment.

Best,

[Your name]

[LinkedIn or portfolio]

## Deck narration if the recipient asks for a short video

| Slide | Approximate time | Spoken script |
| --- | --- | --- |
| 1 | 0–12 seconds | “I built CareFlow AI to show how a healthcare document moves from source material to a reviewed record and a traceable answer.” |
| 2 | 12–27 seconds | “The reviewer compares an extracted field with the original page. This 12.3 value is intentionally wrong in the synthetic fixture, and the reviewer corrects it to 12.8 before approval.” |
| 3 | 27–42 seconds | “The assistant uses approved evidence for a single patient. It returns dates and citations, and it abstains when blood type is absent.” |
| 4 | 42–57 seconds | “The app uses Next.js, FastAPI, a persistent Python worker, PostgreSQL and pgvector. It also includes summary review and a defined FHIR R4 subset.” |
| 5 | 57–75 seconds | “The local workflow has passing tests and a deterministic offline evaluation. I’d welcome a conversation about the engineering decisions and what it would take to make a system like this production ready.” |

Personalize the first sentence for each recipient. Do not imply their team uses CareFlow or that CareFlow has clinical users.
