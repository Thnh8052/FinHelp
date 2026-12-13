# End-to-end latency, demo notebooks (14/12)

Code: tag thesis-freeze-2026-12-13 (backend of the eval worktree); GPU: remote worker (2x T4); 30 questions one after another after one warm-up; cost not captured (the app counts its model calls in its own context, so the script's counter and its 0.30 USD cap saw nothing); expected about 0.14 USD from the per-question costs of the tag runs. 30/30 answers written (196 to 3,680 characters).

| Kind | n | first text: median / p90 / max (s) | total: median / p90 / max (s) |
| --- | --- | --- | --- |
| single | 15 | 5.57 / 6.40 / 7.25 | 6.58 / 7.84 / 10.42 |
| multi | 15 | 11.70 / 15.31 / 15.74 | 15.55 / 21.15 / 21.65 |

Median seconds per step (trace timings of the app):

| Kind | understood | plan (sub-queries / planner) | search | of which rerank | answer (generate) | first text | total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single | 0.34 | 2.42 | 1.87 | - | 2.15 | 5.57 | 6.58 |
| multi | 0.34 | 2.17 | 7.54 | 7.06 | 4.93 | 11.69 | 15.55 |
