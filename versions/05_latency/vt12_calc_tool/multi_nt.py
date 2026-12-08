"""VT-12d: SYSTEM_V5_NT (owner approved 08/12/2026): the answer-shape part of SYSTEM_V5 rewritten for the no-thinking tool arm (calculation
first, verdict last) and two stricter tool lines. Every other line of SYSTEM_V5 is unchanged; SYSTEM_V5 itself is not touched.

Questions: the 20 Gold v2 questions whose judge label differed between ON (04/12) and the first tool run (VT-12c), plus 20 controls drawn with a
fixed seed from the questions both arms got right. Rule written before the run: recover >= 8 of the 12 lost, keep >= 7 of the 8 gained, lose
<= 1 of the 20 controls; questions where the model wrote a calculation without calling the tool are reported.

  --check           show that the replacement applies to every request (no API call)
  --live --max-usd X
"""
import argparse
import json
import random
import sys
from pathlib import Path

import multi_tool as mt
import run as vt12

e2e = mt.e2e
OUT = mt.HERE / "results" / "multi_nt"
CONTROL_SEED = 20261208

OLD_SHAPE_HEAD = """- Shape the answer to the question:
  1. One figure or a yes/no: answer in one or two sentences, with the key figure (unit and period) or the verdict in **bold** and its
     citation, e.g. "In FY2023, revenue was **CAD 20,604 million** [2]." No heading and no table.
  2. A comparison, ranking or change across two or more periods, companies or segments:
     - If a scope or source-mapping note is needed, give it first in one sentence.
     - Then a GFM Markdown table of the compared figures,"""
NEW_SHAPE_HEAD = """- Shape the answer to the question. You write without a separate reasoning step, so write in the order you work: calculations first,
  verdict last.
  1. A figure printed in the excerpts, with no calculation: one or two sentences with the figure (unit and period) in **bold** and its
     citation, e.g. "In FY2023, revenue was **CAD 20,604 million** [2]." No heading and no table.
  2. Anything that needs a calculation, comparison, ranking, sign or a yes/no verdict:
     - If a scope or source-mapping note is needed, give it first in one sentence. It states no result.
     - Then the calculation, under a "Calculation" label in the question's language: the formula in one line, one bullet per input
       (company, line item as printed, period, figure with unit, citation), then each step with the value the `calculate` tool returned.
     - Then, when two or more periods, companies or segments are compared, a GFM Markdown table of the compared figures,"""
OLD_SHAPE_TAIL = """     - Compare like items; do not add rows that only one entity reports.
     - Below the table, put presentation differences, breakdowns and currency caveats as short bullets under a "Notes" label in the
       question's language.
     - Then the formula and its inputs as short bullets, then the conclusion in one sentence, checked against the table, with the key
       result in **bold**.
  3. A metric derived from components for one period: the formula in one line, the inputs as bullets (company, line item as printed,
     period, figure with unit, citation), then the calculation and the result in **bold**.
"""
NEW_SHAPE_TAIL = """     - Compare like items; do not add rows that only one entity reports.
     - When the question asks for a ranking, put the table rows in the order of the calculated results.
     - Then "Notes" bullets, if needed: presentation differences, breakdowns and currency caveats, in the question's language.
     - Last, the conclusion in one sentence, read off the calculated values, with the key result or verdict in **bold**.
     - Never state a verdict, ranking, sign or direction (higher/lower, positive/negative, rose/fell) before the calculation.
"""
TOOL_PROMPT_NT = """

Calculations
- Call the `calculate` tool for every calculated figure, even a single subtraction or division, and use the value it returns.
  Never compute a result yourself.
- Base every comparison you state (higher/lower, positive/negative, rose/fell) on values the tool returned."""


def to_nt(system: str) -> str:
    for old in (OLD_SHAPE_HEAD, OLD_SHAPE_TAIL):
        if system.count(old) != 1:
            raise ValueError("SYSTEM_V5 shape text not found once: " + old[:60])
    return system.replace(OLD_SHAPE_HEAD, NEW_SHAPE_HEAD).replace(OLD_SHAPE_TAIL, NEW_SHAPE_TAIL)


def pick(rows):
    def load(p):
        return {r["id"]: r["grade"] for r in map(json.loads, open(p, encoding="utf-8"))}
    on, tool = load(mt.OLD / "judge_luna.jsonl"), load(mt.OUT / "judge_luna.jsonl")
    flipped = [i for i in on if (on[i] == "correct") != (tool[i] == "correct")]
    both = sorted(i for i in on if on[i] == "correct" and tool[i] == "correct")
    controls = random.Random(CONTROL_SEED).sample(both, 20)
    ids = set(flipped) | set(controls)
    groups = {i: ("lost" if on[i] == "correct" else "gained") for i in flipped} | {i: "control" for i in controls}
    return [r for r in rows if r["financebench_id"] in ids], groups


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--max-usd", type=float, default=None)
    ap.add_argument("--all200", action="store_true", help="every Gold v2 question (owner approved 08/12: with --required, about 0.9 USD)")
    ap.add_argument("--required", action="store_true", help="force a tool call on the first round")
    ap.add_argument("--pilot", type=int, default=0)
    ap.add_argument("--ids", default="", help="comma-separated Gold v2 ids (with --all200 --required), written to results/multi_nt_req_ids")
    a = ap.parse_args()
    global OUT
    rows, groups = pick(e2e.load_gold_v2())
    if a.all200:
        rows, groups = e2e.load_gold_v2(), {}
        rows = e2e.pilot_sample(rows, a.pilot) if a.pilot else rows
        if a.ids:
            wanted = set(a.ids.split(","))
            rows = [r for r in rows if r["financebench_id"] in wanted]
        OUT = mt.HERE / "results" / ("multi_nt_req_ids" if a.ids else "multi_nt_req_200" if a.required else "multi_nt_200")
    mt.FORCE_FIRST_TOOL = a.required
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "groups.json").write_text(json.dumps(groups, indent=1), encoding="utf-8")
    import os
    import shutil
    os.chdir(e2e.BACKEND_DIR)
    if not (OUT / "unlisted.jsonl").exists():
        shutil.copy(mt.OLD / "unlisted.jsonl", OUT / "unlisted.jsonl")
    if a.check:
        from collections import Counter
        print(Counter(groups.values()))
        print(to_nt(e2e.generator.SYSTEM_V5)[:200], "... replacement applies to SYSTEM_V5")
        return
    mt.OUT = OUT  # tool_calls.jsonl goes here
    vt12.TOOL_PROMPT = TOOL_PROMPT_NT
    mt.SYSTEM_TRANSFORM = to_nt
    e2e.generator.chat_completion = mt.tool_chat_completion_factory()
    print(json.dumps(e2e.run(e2e.MULTI, rows, "live", OUT, a.max_usd, concurrency=4), indent=2))


if __name__ == "__main__":
    main()
