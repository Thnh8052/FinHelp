"""Trial of the substitute rule the owner approved on 10/12/2026 (prompt text only; backend untouched): SYSTEM_V5 is patched in this process,
so build_messages and the tool-mode prompt (_to_nt) both carry it. Excerpts are the phase A ones; only the answer call changes.

Arms: single (FinanceBench 150), multi (Gold v2 200) with the rule -> results/<part>_subst/ ; vi = the 20 Vietnamese FinanceBench questions of
VT-12 (versions/05_latency/vt12_calc_tool/a_runs.py), answered with (subst) and without (base) the rule -> results/vi_<arm>/.
Rule written before the run (owner, 10/12):
  1. no answer that uses a substitute line item still states a verdict on it (read by hand);
  2. at most 2 questions correct in phase A turn into a refusal or "partial" because of the rule;
  3. total correct does not fall by more than the run-to-run spread measured on the 30 + 30 repeats.

  python subst_trial.py --part single|multi|vi [--arm subst|base] --mode dry|live [--max-usd X]
"""
from __future__ import annotations

import argparse
import ast
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import phase_a  # noqa: E402

e2e = phase_a.e2e
gen = e2e.generator
OLD_REF = "silently replace it with another line item (if you use a close substitute, name it as a substitute)."
NEW_REF = 'silently replace it with another line item (see "When the excerpts are not enough").'
ANCHOR = """  selected reports. Do not estimate the missing part.
"""
NEW_RULE = """- If a line item the question needs is not in the excerpts and you use a different line item in its place, name the substitute
  and present the result only as an approximation based on it. Do not base a yes/no, higher/lower, ranking or other verdict on a
  substitute: say that the verdict needs the missing item, and set the status to "partial". The same item under another name
  (e.g. net sales for revenue) is not a substitute.
"""
VI_SOURCE = HERE.parents[1] / "05_latency" / "vt12_calc_tool" / "a_runs.py"


def patched(system: str) -> str:
    for old in (OLD_REF, ANCHOR):
        if system.count(old) != 1:
            raise ValueError(f"the line to change is not in the system prompt exactly once: {old[:50]!r}")
    return system.replace(OLD_REF, NEW_REF).replace(ANCHOR, ANCHOR + NEW_RULE)


def apply() -> None:
    gen.SYSTEM_V5 = patched(gen.SYSTEM_V5)


def vi_rows():
    """The 20 hand-translated questions (VT-12), read without importing a_runs (it would set up another backend)."""
    tree = ast.parse(VI_SOURCE.read_text(encoding="utf-8"))
    vi = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "VI")
    fb = {r["financebench_id"]: r for r in e2e.load_fb150()}
    return [dict(fb[i], question=q) for i, q in vi.items()]


def out_dir(part: str, arm: str) -> Path:
    return HERE / "results" / f"{part}_{arm}"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--part", choices=("single", "multi", "vi"), required=True)
    ap.add_argument("--arm", choices=("subst", "base"), default="subst")
    ap.add_argument("--mode", choices=("dry", "live", "replay"), default="dry")
    ap.add_argument("--max-usd", type=float, default=None)
    a = ap.parse_args()
    phase_a.check_settings()
    if a.part != "vi" and a.arm == "base":
        raise SystemExit("the base arm of single / multi is phase A itself (results/single, results/multi)")
    if a.arm == "subst":
        apply()
    run = e2e.MULTI if a.part == "multi" else phase_a.PARTS["single"][0]
    rows = vi_rows() if a.part == "vi" else phase_a.PARTS[a.part][1]()
    out = out_dir(a.part, a.arm)
    out.mkdir(parents=True, exist_ok=True)
    if run == e2e.MULTI and not (out / "unlisted.jsonl").exists():
        shutil.copy(phase_a.out_dir("multi", 1) / "unlisted.jsonl", out / "unlisted.jsonl")
    print(json.dumps(e2e.run(run, rows, a.mode, out, a.max_usd), indent=2))


if __name__ == "__main__":
    main()
