# Tool traces of the 20 answers flagged "contradicts the excerpts" (tag faithfulness audit)

`python rerun_trace.py . live 0.15` (14/12, 0.024 USD): the 20 questions re-written on the tag backend, same requests (request_sha equal to
results/single_tag and results/multi_tag for 20/20), each answer now carrying `tool_calls`. Answers in results/single_tag_trace and multi_tag_trace.

- 19/20 answers called a tool (financebench_id_01091 is qualitative: tool_choice auto, none called). 53 calls: 46 calculate, 7 compare.
- calculate: 0 errors, every value right for the expression sent. Remaining errors come from what is sent (formula, rows), not from arithmetic:
  mdg_b13_012 on the tag subtracted operating incomes over one revenue (12.96 points); this re-run used the two margins (17.2 % and 5.9 %).
- compare, financebench_id_02416 (Pfizer): the model sent 2.0 (USD billions), 11.2 (USD billions) and 322 (USD millions) as bare numbers; the tool
  has no unit and ranked 322 first. The answer then printed that ranking "by stated amount, not like-for-like". Root cause of the ranking error:
  `compare` takes values of different scales without converting or refusing them.
- compare, financebench_id_01902: "(6.4)%" was refused (the parser accepts "(6.4%)" and "-6.4%", not the percent sign after the bracket);
  the model retried with "-6.4%".
- mdg_b19_007: compare called on segment counts (5 vs 2): a call with nothing to decide, under tool_choice "required".

## Trial of the scale-aware compare (branch fix/compare-units 0242d0f), 14/12
`python compare_fix_trial.py . <fix worktree>/backend/app/modules/generation/calculator.py` (0.0021 USD, results/single_compare_fix):
one live answer of financebench_id_02416. The model called compare on the closing dates only (no amounts), listed the three acquisitions in
the note's order and made no ranking claim: no contradiction, but the new `scale` field was not exercised. One sample.

## Ranking question over mixed scales, fixed vs old compare (14/12, 0.0065 USD, results/compare_rank_trial)
`python compare_fix_trial2.py . <fix calculator.py>`: "Rank the three acquisitions ... by the consideration paid" on the stored excerpts of 02416.
- fixed (3 English + 1 Vietnamese): 4/4 sent `scale` (billion, billion, million) and ranked Array > Trillium > Therachon, right.
- old (2 English): 2/2 converted 322 million to 0.322 itself and ranked right.
When the question asks for the ranking, the model converts on its own; the 14/12 error came from a ranking the model added unasked, with the scale
left in the labels. The scale field removes that path; this trial cannot show a gain on asked rankings (both arms right).
