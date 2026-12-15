# M4 retrieval comparison, first local run

The 24-case synthetic challenge set at version `14655e44815d80167af8c3ca9ab6f6f30e364630d048cf537a881d5ec6a717a3` was evaluated through the actual PostgreSQL retrieval query, approved-document joins and offline hashed pgvector embeddings. Each run used top-k 6 and the same dataset. Fixture records were rolled back. This is a development dataset previously used in M3. It is not an independent held-out result.

| Method | Case agreement | Recall | Precision | MRR | Citation validity | Median / p95 service ms |
| --- | --- | --- | --- | --- | --- | --- |
| Keyword | 23/24 | 18/18 | 18/22 | 1.0 | 18/18 | 5.31 / 17.94 |
| Vector | 24/24 | 18/18 | 18/60 | 0.8 | 16/16 | 6.88 / 19.27 |
| Hybrid | 24/24 | 18/18 | 18/22 | 0.8 | 16/16 | 4.51 / 17.18 |

Keyword case 21 failed because it returned unsupported citations. The report counted 2 unsupported claims among 18 keyword claims, compared with 0/16 for vector and hybrid. The five-case differences in citations mean the methods answered with different evidence sets. The M3 50-case result remains historical and used fixture-selected retrieval methods. Its 50/50 agreement cannot be compared as a held-out outcome.

Recall and precision use relevant document chunks from the fixture ground truth. Precision counts all returned chunks on positive queries. MRR scores first relevant rank. Service timing excludes fixture setup, indexing, HTTP and persistence. The reported checks use exact synthetic ground truth and citation integrity checks. No human clinical assessment or live semantic embedding run was performed. Low latency measures offline computation only.

Reproduce with `python dev.py evaluate --dataset challenge --method keyword --k 6`, then repeat with `vector` and `hybrid`. A separate held-out natural-language dataset remains to be created and frozen.
