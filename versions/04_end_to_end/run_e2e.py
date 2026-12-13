"""Run the end-to-end system (question -> stored retrieval -> production answer call -> judge) for one configuration.

Retrieval is read from stored results, so no GPU is needed:
  single / multi        production as it runs now (tool mode, prompt v5): FinanceBench 150 with the decomposer's thinking off (VT-03),
                        Gold v2 200 with the v4 plans and reranker scores locked in versions/_shared/snapshots
  single_r3f            FinanceBench with the older ranking (decomposer thinking on, = 01_single_doc/v3_chandra_final R3f)
  own_knowledge         no excerpt: the model answers from its own knowledge (lower bound)
  oracle_pages          the gold evidence pages, production parser text (upper bound of retrieval)
  paper_baseline        the 6 chunks of the FinanceBench paper retrieval (01_single_doc/v0_paper_baselines BL1): retrieval baseline
  pymupdf_sliding / pymupdf_structure / production_parser_sliding   the parser x chunking stores (versions/04_end_to_end/work)
Answers go to results/<config>/ (repeats 2, 3 of the 30 + 30 stability sample: results/<config>_r<N>/). Every answer is cached with the
hash of the exact request: --mode replay reads them back without any call and fails if the request changed (prompt, excerpts, notes).

  python run_e2e.py --config single                       replay (0 USD): rebuilds every request and checks it against the stored answers
  python run_e2e.py --config multi --mode dry             cost estimate, no call
  python run_e2e.py --config single --mode live --max-usd 0.4 --judge        answer what is missing, then judge (PAID)
  python run_e2e.py --config multi --mode live --max-usd 0.2 --repeat 2 --judge
  python summarize.py                                      tables of every judged run -> results/SUMMARY.md (0 USD)
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e2e  # noqa: E402  (puts the worktree backend on sys.path and loads its settings)
import judge  # noqa: E402

CONFIGS = {  # config -> (e2e run, question loader)
    "single": ("production_single_doc_nothink", e2e.load_fb150),
    "multi": (e2e.MULTI, e2e.load_gold_v2),
    "multi_own_knowledge": (e2e.MULTI_OWN, e2e.load_gold_v2),
    "multi_oracle_pages": (e2e.MULTI_ORACLE, e2e.load_gold_v2),
    "single_r3f": ("production_single_doc", e2e.load_fb150),
    "own_knowledge": ("own_knowledge", e2e.load_fb150),
    "oracle_pages": ("evidence_pages_markdown", e2e.load_fb150),
    "paper_baseline": ("paper_baseline", e2e.load_fb150),
    "pymupdf_sliding": ("pymupdf_sliding", e2e.load_fb150),
    "pymupdf_structure": ("pymupdf_structure", e2e.load_fb150),
    "production_parser_sliding": ("production_parser_sliding", e2e.load_fb150),
}
SAMPLE = json.loads((HERE / "stability_sample.json").read_text(encoding="utf-8"))["stability_and_hand_grading_sample"]
UNLISTED_CACHE = HERE / "results" / "multi" / "unlisted.jsonl"  # the unlisted-company check of the 200 Gold v2 questions


def question_set(config):
    return "gold_v2" if CONFIGS[config][1] is e2e.load_gold_v2 else "fb150"


def check_settings():
    s = e2e.settings
    if s.ANSWER_MODE != "tool" or s.GENERATION_PROMPT != "v5":
        raise SystemExit(f"these runs measure production: ANSWER_MODE tool and prompt v5, got {s.ANSWER_MODE} / {s.GENERATION_PROMPT}")


def select(rows, config, repeat, pilot):
    if repeat > 1:
        by_id = {r["financebench_id"]: r for r in rows}
        rows = [by_id[i] for i in SAMPLE["gold_v2_test" if question_set(config) == "gold_v2" else "fb150"]]
    return e2e.pilot_sample(rows, pilot) if pilot else rows


def out_dir(config, repeat, label=""):
    name = config if repeat == 1 else f"{config}_r{repeat}"
    return HERE / "results" / (f"{name}_{label}" if label else name)


def unlisted_source(config, label):
    """Where a multi-doc run takes the unlisted-company check from: the production run with the same label (same questions, same notebooks);
    None = ask it again (a labelled production run)."""
    if CONFIGS[config][0] == e2e.MULTI and not reuse_unlisted_cache(label):
        return None
    return out_dir("multi", 1, label) / "unlisted.jsonl"


def reuse_unlisted_cache(label):
    """Only the unlabelled final run reuses the stored unlisted-company check; a labelled re-run (another backend) asks it again."""
    return not label


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", choices=tuple(CONFIGS), required=True)
    ap.add_argument("--mode", choices=("dry", "live", "replay"), default="replay")
    ap.add_argument("--max-usd", type=float, default=None, help="spending cap of the answers (live only)")
    ap.add_argument("--pilot", type=int, default=0, help="only this many questions, a fixed sample")
    ap.add_argument("--repeat", type=int, choices=(1, 2, 3), default=1, help="2 or 3: the 30 + 30 stability sample again")
    ap.add_argument("--judge", action="store_true", help="after the answers, judge every one not judged yet (PAID)")
    ap.add_argument("--judge-cap", type=float, default=0.06)
    ap.add_argument("--label", default="", help="results/<config>_<label>: a re-run beside the stored answers, e.g. tag (the frozen backend)")
    a = ap.parse_args()
    check_settings()
    run, load = CONFIGS[a.config]
    out = out_dir(a.config, a.repeat, a.label)
    out.mkdir(parents=True, exist_ok=True)
    src = unlisted_source(a.config, a.label) if run in (e2e.MULTI, e2e.MULTI_ORACLE) else None
    if src and src.exists() and src != out / "unlisted.jsonl" and not (out / "unlisted.jsonl").exists():
        shutil.copy(src, out / "unlisted.jsonl")
    print(json.dumps(e2e.run(run, select(load(), a.config, a.repeat, a.pilot), a.mode, out, a.max_usd), indent=2))
    if a.judge:
        judge.configure(question_set(a.config), out)
        golds, recs = judge._inputs()
        res, spent = judge.run(golds, list(recs.values()), judge.JUDGED, judge.http_post(judge.api_key()), a.judge_cap)
        judge.SUMMARY.write_text(judge.summary(golds, recs, judge._load(judge.JUDGED)), encoding="utf-8")
        print(f"judged {len(res)}; spent so far ${spent:.4f} (cap {a.judge_cap}) -> {judge.SUMMARY}")


if __name__ == "__main__":
    main()
