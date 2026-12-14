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
