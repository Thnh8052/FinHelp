# XML-tagged blocks in the tool-mode prompt: 40-question trial (14/12)

Branch feat/prompt-blocks 0725a3b (owner approved the draft 14/12; same words and lines, checked on the 344 tag prompts).
`python prompt_blocks_trial.py <branch generator.py> live --judge`: the same 40 questions as PROMPT_CC_TRIAL (20 flagged "contradicts the
excerpts" + 20 others, seed 20261214), tag excerpts and notes. Answers 0.1466 USD, judge 0.0077 USD.

| Group | n | tag | consistency checks | blocks |
| --- | --- | --- | --- | --- |
| FinanceBench, contradiction | 12 | 11 | 11 | 11 |
| FinanceBench, other | 10 | 7 | 6 | 7 |
| MultiDoc, contradiction | 8 | 7 | 7 of 7 | 7 |
| MultiDoc, other | 10 | 9 | 8 of 9 | 8 |
| All | 40 | 34 | 32 of 38 | 33 |

Flips against the tag: fb_expert_009 right -> wrong (missing part), financebench_id_01865 wrong -> not answered (also under the
consistency checks). Output tokens 27,735 (tag 27,816). No difference beyond sampling noise on right/wrong; faithfulness not graded.

## Faithfulness (14/12, gpt-6-luna as for the tag, 0.0599 USD)
`run.py --label prompt_blocks --all` (40) and `--label tag_trace --all` (the 20 flagged questions re-written with the tag prompt, as control).

| Group | Answers | grounded | partial | ungrounded | contradiction |
| --- | --- | --- | --- | --- | --- |
| 20 flagged | tag (selected for contradiction) | 0 | 2 | 18 | 20 |
| 20 flagged | tag prompt, re-written 14/12 | 7 | 7 | 6 | 5 |
| 20 flagged | blocks | 9 | 6 | 5 | 5 |
| 20 others | tag | 13 | 3 | 4 | 0 |
| 20 others | blocks | 9 | 9 | 2 | 0 |

Re-writing alone takes the 20 flagged answers from 20 contradictions to 5: most flags are sampling, not the prompt. Blocks: 5, the same.
Two questions contradict in both re-writes: financebench_id_00605 (the report's "fiscal 2022" read as the question's FY2023) and mdg_b13_012
(margin change computed as an income difference over one revenue). No new contradiction among the 20 others. The block split shows no
measurable effect on right/wrong or on faithfulness at this size.
