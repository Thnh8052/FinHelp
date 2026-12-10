"""final_eval.md phase A: production answers (tool mode, prompt v5) on FinanceBench 150 + Gold v2 200 at the locked commit, plus two repeat
runs on the 30 + 30 stability sample (same excerpts: only the answer call is repeated). Retrieval is read from stored results, no GPU:
  single = production_single_doc_nothink (decomposer thinking off, as production since 08/12; versions/05_latency/vt03 OFF ranking)
  multi  = production_multi_doc (v4 plans and Qwen scores locked in versions/_shared/snapshots)
Answers: results/<part>/ (repeat 1) and results/<part>_r<N>/ (repeats 2, 3). Judge afterwards with
  python ../../04_end_to_end/judge.py --set fb150|gold_v2 --results <folder> --dry | --all --cap X

  python phase_a.py --part single --mode dry
  python phase_a.py --part multi --mode live --max-usd 1.0 [--pilot 10] [--repeat 2]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "04_end_to_end"))
import e2e  # noqa: E402  (puts the worktree backend on sys.path and loads its settings)

PARTS = {"single": ("production_single_doc_nothink", e2e.load_fb150), "multi": (e2e.MULTI, e2e.load_gold_v2)}
SAMPLE_KEYS = {"single": "fb150", "multi": "gold_v2_test"}
SAMPLE = json.loads((HERE / "sample.json").read_text(encoding="utf-8"))["stability_and_hand_grading_sample"]
UNLISTED_CACHE = e2e.E2E_DIR / e2e.MULTI / "results" / "unlisted.jsonl"  # the unlisted-company check of the same 200 questions (04/12)


def check_settings():
    s = e2e.settings
    if s.ANSWER_MODE != "tool" or s.GENERATION_PROMPT != "v5":
        raise SystemExit(f"phase A measures production: ANSWER_MODE tool and prompt v5, got {s.ANSWER_MODE} / {s.GENERATION_PROMPT}")


def select(rows, part, repeat, pilot):
    if repeat > 1:
        by_id = {r["financebench_id"]: r for r in rows}
        rows = [by_id[i] for i in SAMPLE[SAMPLE_KEYS[part]]]
    return e2e.pilot_sample(rows, pilot) if pilot else rows


def out_dir(part, repeat):
    return HERE / "results" / (part if repeat == 1 else f"{part}_r{repeat}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--part", choices=tuple(PARTS), required=True)
    ap.add_argument("--mode", choices=("dry", "live", "replay"), default="dry")
    ap.add_argument("--max-usd", type=float, default=None)
    ap.add_argument("--pilot", type=int, default=0)
    ap.add_argument("--repeat", type=int, choices=(1, 2, 3), default=1)
    a = ap.parse_args()
    check_settings()
    run, load = PARTS[a.part]
    out = out_dir(a.part, a.repeat)
    out.mkdir(parents=True, exist_ok=True)
    if run == e2e.MULTI and UNLISTED_CACHE.exists() and not (out / "unlisted.jsonl").exists():
        shutil.copy(UNLISTED_CACHE, out / "unlisted.jsonl")
    print(json.dumps(e2e.run(run, select(load(), a.part, a.repeat, a.pilot), a.mode, out, a.max_usd), indent=2))


if __name__ == "__main__":
    main()
