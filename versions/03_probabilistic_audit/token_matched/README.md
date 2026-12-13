# Same-token baselines (14/12)

Question: the final configuration sends more context tokens than the baselines.
Does its gain come from sending more text, or from better retrieval?
Each baseline is given about the same token budget as the final configuration and compared again.
Everything here is offline: cached embeddings, cached rerank scores, no API call, no GPU.

## Single document (FinanceBench, 150 questions)

`single_token_matched.py`: the FinanceBench-paper baseline (bge-base, 1024-character chunks) with more chunks per question.

| Configuration | Compl (all evidence pages sent) | Mean tokens sent |
|---|---|---|
| Baseline, 6 chunks | 48.67 % | 1,317 |
| Baseline, 21 chunks (same tokens as final) | 78.00 % (117/150) | 4,512 |
| Final configuration, 6 chunks | 86.67 % (130/150) | 4,567 |

Paired test, final vs baseline at 21 chunks: +8.67 points, 95 % bootstrap CI [2.00; 15.33], +21 fixed / -8 broken, exact sign test p = 0.024.
A large part of the single-document gain comes from sending more text. The rest is significant.

## Multi document (MultiDoc-200, 187 questions with evidence)

`multi_token_matched_run.py`: shared-pool search (question searched over every report of the notebook), with the same 13,000-token cap as the final configuration instead of 6 chunks.
Output: `multi_v0_tok13k_metrics.json`, `multi_v0a_tok13k_per_question.jsonl`.

| Configuration | PageCompl all | Dev (129) | Test (58) | Chunks | Tokens |
|---|---|---|---|---|---|
| Shared pool, dense only, 13,000 tokens | 39.04 % | 36.43 % | 44.83 % | 16.92 | 12,620 |
| Shared pool + rerank top 20, 13,000 tokens | 42.25 % | 38.76 % | 50.00 % | 16.73 | 12,574 |
| Final configuration | 90.37 % | 93.02 % | 84.48 % | 14.38 | 10,646 |

Paired test, final vs dense at 13,000 tokens: +51.34 points, CI [43.85; 58.82], +98 / -2, p < 0.0001.
More tokens do not fix multi-document retrieval: the gain comes from choosing the right reports and lanes.

Note: the rerank variant reranks the first 20 candidates only (6 query-chunk pairs for ranks 21-40 were not cached); ranks 21-40 keep their search order.
