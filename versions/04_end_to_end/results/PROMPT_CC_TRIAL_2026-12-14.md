# Consistency checks in the tool-mode prompt: 40-question trial (14/12)

Branch feat/prompt-consistency f304759 (owner approved the wording 14/12). `python prompt_cc_trial.py <branch generator.py> live --judge`:
the 20 tag answers flagged "contradicts the excerpts" + 20 others (10 FinanceBench, 10 MultiDoc, seed 20261214), tag excerpts and notes.
Answers 0.136 USD (2 MultiDoc questions not run: cap 0.08 per set reached, mdg_b19_007 and mdg_b20_005), judge 0.0074 USD.

| Group | n | correct, new prompt | correct, tag | answer cost new / tag (USD) |
| --- | --- | --- | --- | --- |
| FinanceBench, contradiction | 12 | 11 | 11 | 0.0320 / 0.0287 |
| FinanceBench, other | 10 | 6 | 7 | 0.0258 / 0.0223 |
| MultiDoc, contradiction | 7 | 7 | 6 | 0.0360 / 0.0359 |
| MultiDoc, other | 9 | 8 | 8 | 0.0418 / 0.0386 |
| All | 38 | 32 | 32 | |

Flips: 02608 and mdg_b13_012 wrong -> right; 01226 right -> wrong (missing part), 01865 wrong -> not answered, 00521 right -> wrong.
00521 (Ulta, "FY2023 and FY2022"): the answer kept the report's labels (fiscal 2022 / fiscal 2021) as the new period line asks, and the judge
read that as the wrong years. Output tokens unchanged (26,544 vs 26,745). Faithfulness of these answers not graded yet.
