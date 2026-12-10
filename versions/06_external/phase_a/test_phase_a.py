"""Tests for phase_a.py (final_eval.md phase A): which questions, which excerpts, where the answers go. No API call."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import phase_a  # noqa: E402

ROWS = [{"financebench_id": f"q{i}"} for i in range(10)]


def test_main_run_takes_every_question_and_a_pilot_the_fixed_sample():
    assert phase_a.select(ROWS, "single", repeat=1, pilot=0) == ROWS
    pilot = phase_a.select(ROWS, "single", repeat=1, pilot=3)
    assert len(pilot) == 3 and pilot == phase_a.e2e.pilot_sample(ROWS, 3)


def test_stability_repeats_take_the_30_plus_30_sample_of_sample_json():
    fb = phase_a.e2e.load_fb150()
    gold = phase_a.e2e.load_gold_v2()
    got_fb = phase_a.select(fb, "single", repeat=2, pilot=0)
    got_gold = phase_a.select(gold, "multi", repeat=3, pilot=0)
    assert [r["financebench_id"] for r in got_fb] == phase_a.SAMPLE["fb150"] and len(got_fb) == 30
    assert [r["financebench_id"] for r in got_gold] == phase_a.SAMPLE["gold_v2_test"] and len(got_gold) == 30


def test_each_run_has_its_own_folder():
    assert phase_a.out_dir("single", 1) == HERE / "results" / "single"
    assert phase_a.out_dir("multi", 2) == HERE / "results" / "multi_r2"


def test_single_doc_uses_the_production_ranking_with_decomposer_thinking_off():
    run, _ = phase_a.PARTS["single"]
    assert run == "production_single_doc_nothink"
    ranked_file, store = phase_a.e2e.RETRIEVAL_RUNS[run]
    assert ranked_file.name == "per_question_off.jsonl" and "vt03_decomposer_thinking" in str(ranked_file)
    ranked = phase_a.e2e._ranked(run)
    old = phase_a.e2e._ranked("production_single_doc")  # R3f: 148 questions get 6 chunks, 2 get 5
    assert len(ranked) == 150 and all(len(ranked[i]) == len(old[i]) for i in old)
    assert set(c for v in ranked.values() for c in v) <= set(phase_a.e2e._store(run))


def test_answers_are_written_in_tool_mode_on_prompt_v5():
    phase_a.check_settings()
    assert phase_a.e2e.settings.ANSWER_MODE == "tool" and phase_a.e2e.settings.GENERATION_PROMPT == "v5"
