"""Tests for run_e2e.py: which configuration, which questions, where answers go. No API call."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import run_e2e as r  # noqa: E402

ROWS = [{"financebench_id": f"q{i}"} for i in range(10)]


def test_configs_map_to_e2e_runs_and_the_right_question_set():
    assert r.CONFIGS["single"][0] == "production_single_doc_nothink" and r.CONFIGS["multi"][0] == r.e2e.MULTI
    assert r.CONFIGS["own_knowledge"][0] == "own_knowledge" and r.CONFIGS["oracle_pages"][0] == "evidence_pages_markdown"
    assert r.CONFIGS["paper_baseline"][0] == "paper_baseline" and r.question_set("paper_baseline") == "fb150"
    assert r.CONFIGS["multi_own_knowledge"][0] == r.e2e.MULTI_OWN and r.question_set("multi_own_knowledge") == "gold_v2"
    assert r.CONFIGS["multi_oracle_pages"][0] == r.e2e.MULTI_ORACLE and r.question_set("multi_oracle_pages") == "gold_v2"
    assert all(run in r.e2e.RUNS for run, _ in r.CONFIGS.values())
    assert r.question_set("multi") == "gold_v2" and r.question_set("single") == "fb150" and r.question_set("oracle_pages") == "fb150"


def test_main_run_takes_every_question_and_a_pilot_the_fixed_sample():
    assert r.select(ROWS, "single", repeat=1, pilot=0) == ROWS
    assert r.select(ROWS, "single", repeat=1, pilot=3) == r.e2e.pilot_sample(ROWS, 3)


def test_repeats_take_the_30_plus_30_stability_sample():
    fb = r.select(r.e2e.load_fb150(), "single", repeat=2, pilot=0)
    gold = r.select(r.e2e.load_gold_v2(), "multi", repeat=3, pilot=0)
    assert [x["financebench_id"] for x in fb] == r.SAMPLE["fb150"] and len(fb) == 30
    assert [x["financebench_id"] for x in gold] == r.SAMPLE["gold_v2_test"] and len(gold) == 30


def test_each_run_has_its_own_folder_under_results():
    assert r.out_dir("single", 1) == HERE / "results" / "single"
    assert r.out_dir("multi", 2) == HERE / "results" / "multi_r2"
    assert r.out_dir("own_knowledge", 1) == HERE / "results" / "own_knowledge"


def test_a_labelled_run_gets_its_own_folder_and_does_not_reuse_the_old_unlisted_check():
    """A re-run on another backend (e.g. the frozen tag) writes beside the old answers, never over them, and asks the unlisted check again."""
    assert r.out_dir("single", 1, "tag") == HERE / "results" / "single_tag"
    assert r.out_dir("multi", 2, "tag") == HERE / "results" / "multi_r2_tag"
    assert r.reuse_unlisted_cache("") and not r.reuse_unlisted_cache("tag")


def test_the_oracle_run_reads_the_unlisted_check_of_the_production_run_with_the_same_label():
    """Same question and notebook, so the same unlisted-company check: the oracle reuses the production run's answer to it, never pays twice."""
    assert r.unlisted_source("multi_oracle_pages", "tag") == HERE / "results" / "multi_tag" / "unlisted.jsonl"
    assert r.unlisted_source("multi_oracle_pages", "") == HERE / "results" / "multi" / "unlisted.jsonl"
    assert r.unlisted_source("multi", "") == HERE / "results" / "multi" / "unlisted.jsonl" and r.unlisted_source("multi", "tag") is None


def test_single_doc_uses_the_production_ranking_with_decomposer_thinking_off():
    ranked_file, _ = r.e2e.RETRIEVAL_RUNS["production_single_doc_nothink"]
    assert ranked_file.name == "per_question_off.jsonl" and "vt03_decomposer_thinking" in str(ranked_file)
    ranked, old = r.e2e._ranked("production_single_doc_nothink"), r.e2e._ranked("production_single_doc")
    assert len(ranked) == 150 and all(len(ranked[i]) == len(old[i]) for i in old)


def test_the_multi_doc_unlisted_check_is_read_from_the_final_run():
    assert r.UNLISTED_CACHE == HERE / "results" / "multi" / "unlisted.jsonl" and r.UNLISTED_CACHE.exists()


def test_answers_are_written_in_tool_mode_on_prompt_v5():
    r.check_settings()
