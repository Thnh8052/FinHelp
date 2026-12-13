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
