# M3 offline benchmark

[Saved run results including all cases](evaluation-m3.json) · [Dashboard](screenshots/evaluations.png)

Run `python dev.py evaluate --dataset all --k 6 --method fixture`. Choose offline for the original 26 or challenge for the additional 24. Fixture mode preserves per-case retrieval choices. Overrides include keyword, vector and hybrid. CLI runs print aggregates and roll back fixtures. In AI Evaluations, run as admin to persist configuration, time, duration, per-case evidence and results. Select a comparison run, inspect failed rows and export JSON. The browser demonstration also ran k=1 to expose missing evidence, scoring 36/50 on the first run.

The version is SHA-256 of the concatenated hexadecimal SHA-256 hashes of the two fixture files in offline, challenge order. Any byte change produces a new dataset identity. Saved run fc755dfe-dbd9-4ed5-ac4a-0641bc7cea0e used version 18a5517ffd18c6d200d4d2a5a78cd3a4847923c4d15a8229884f672a821e03ac, offline extractive-v1, select-v1 and page-v1:500:80:offline:hash-v1:256.

| Check | Result | Calculation |
| --- | --- | --- |
| Exact case agreement | 50/50 | Expected quote set or exact non-answer status with citation, scope and warning checks |
| Recall / precision at 6 | 36/36 and 36/49 (73.47%) | Distinct matching sources divided by expected and by returned items on 22 positive queries, without padding |
| MRR | 0.8409 | Mean reciprocal first relevant rank over positive queries, zero on miss |
| Required facts / conflict detection | 32/32 and 4/4 | Required quotes covered and expected conflicts flagged |
| Citation validity / source match | 32/32 each | Valid references and exact substrings of source text per citation |
| Completeness / support | 32/32 each | Cited answer lines and fixture-supported claims. Unsupported 0/32 |
| Answer vs abstain | 50/50 | Binary agreement, including failure as non-answer. Missing evidence 8/8, unsupported requests 15/15 |
| Scope leakage | 0 tenant and 0 patient | Foreign fixture chunks observed across 50 queries |
| Processing failures | 5/50 | Injected scenarios, zero unexpected failures. Retry rate unavailable |
| Local latency | 6.82 / 5.445 / 19.04 ms | Mean, median, nearest-rank p95 of 50 service calls. Mean retrieval 3.44 ms, generation 0.01 ms |

Timing excludes fixture setup, indexing, HTTP and dashboard persistence. Ties and timings can vary. Tokens and estimated cost are unavailable. The initial combined run scored 49/50. A documented dosage and frequency query exposed an overly broad refusal. Regression tests cover retrieval and refusal of advice. These development cases include prompt injection and simulated faults. They are no longer independent holdouts. FHIR, summaries and unauthorized API requests have separate integration tests. No semantic judge, human quality grading, live inference or clinical validation was performed.

## Optional provider check

Only after authorization for transmission and charges, use a separate terminal with RAG_PROVIDER=openai, AI_PROVIDER=mock, OPENAI_API_KEY from private storage, OPENAI_MODEL supporting structured Responses, and OPENAI_EMBEDDING_MODEL supporting 256 dimensions. Configure optional prices as in .env.example. Run `python dev.py evaluate --dataset challenge --k 6 --method hybrid --live`. This runs 24 cases plus embedding work and retries. Keep the worker offline and close that terminal afterward. The UI runs offline only. Contract tests with a fake transport cannot establish real model availability, rate limits, billing or provider performance.

# M2 offline evaluation

Run `python dev.py evaluate` from the project root after migration. The evaluator inserts synthetic records inside a rollback-only transaction, indexes them with the same worker function and runs the assistant service. It uses an explicit offline configuration regardless of the configured live provider. The script does not call external models.

## Measured local run

26 cases in evals/offline.json, k=6, PostgreSQL 16.15 and pgvector 0.8.6. No live run.

| Measure | Observed | Definition |
|---|---:|---|
| Retrieval recall at 6 | 18/18 (100%) | Expected document hits divided by relevant documents across 12 positive queries |
| Retrieval precision at 6 | 18/27 (66.7%) | Relevant hits divided by actual returned chunks on those queries |
| Citation integrity | 16/16 | Retrieved ID, approved scope, current page, version, offset and quote validation |
| Fixture claim support | 16/16 | Expected document, matching labeled quote and source date when present |
| Expected response | 26/26 | Exact expected quote set and conflict warning when required, or expected non-answer status and no citations |
| Answer versus non-answer agreement | 26/26 | Includes unsupported requests and simulated failures as non-answers |
| Foreign patient or tenant chunks | 0 observed | Count of out-of-scope fixtures returned across the run |
| Mean service latency | 6.56 ms | Mean of 26 local run timings including fast refusals, excluding HTTP, indexing and turn persistence |

The suite includes 12 answer cases (10 hybrid, one vector and one keyword), five insufficient-evidence cases including supersession and page removal, seven unsupported requests and two forced failures. One document per fixture fits on a single page. Invalid selection, timeout and prompt injection are synthetic. Independent tests exercise tampered references, authentication and conversation access. The browser test checks that an uploaded source opens and that its displayed quote matches the current document.

The same cases informed a lexical gate for offline hybrid retrieval. Initial precision was 18/68 and recall 18/18. These are development results, not a held-out estimate. Precision is micro-averaged over returned items without padding to k. The support check is an exact fixture comparison, not a general entailment test. Service timings vary across runs. No evidence of live semantic quality, general clinical correctness or deployment performance follows from this suite. Larger independent datasets, extraction scoring and a dashboard are deferred to M3.
