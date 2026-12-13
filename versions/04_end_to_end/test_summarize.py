"""Tests for summarize.py: the numbers of results/ recomputed from the stored files only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import summarize as s  # noqa: E402


def _write(folder, judged, answers):
    folder.mkdir(parents=True)
    (folder / "judge_luna.jsonl").write_text("".join(json.dumps(j) + "\n" for j in judged), encoding="utf-8")
    (folder / "answers.jsonl").write_text("".join(json.dumps(a) + "\n" for a in answers), encoding="utf-8")


def test_counts_labels_causes_and_cost_of_one_run(tmp_path):
    _write(tmp_path / "single", [{"id": "a", "grade": "correct", "cause": "none", "usd": 0.001},
                                 {"id": "b", "grade": "incorrect", "cause": "definition_differs", "usd": 0.001},
                                 {"id": "c", "grade": "not_answered", "cause": "no_answer", "usd": 0.001}],
           [{"id": i, "cost_usd": 0.01} for i in "abc"])
    got = s.run_stats(tmp_path / "single")
    assert got["n"] == 3 and got["labels"] == {"correct": 1, "incorrect": 1, "not_answered": 1}
    assert got["causes"] == {"definition_differs": 1, "no_answer": 1}
    assert abs(got["answer_usd"] - 0.03) < 1e-9 and abs(got["judge_usd"] - 0.003) < 1e-9


def test_stability_over_repeats_uses_only_the_sample_ids(tmp_path):
    ids = ["a", "b"]
    _write(tmp_path / "single", [{"id": "a", "grade": "correct"}, {"id": "b", "grade": "correct"}, {"id": "z", "grade": "incorrect"}], [])
    _write(tmp_path / "single_r2", [{"id": "a", "grade": "correct"}, {"id": "b", "grade": "incorrect"}], [])
    _write(tmp_path / "single_r3", [{"id": "a", "grade": "correct"}, {"id": "b", "grade": "correct"}], [])
    st = s.stability(tmp_path, "single", ids)
    assert st["correct_per_run"] == [2, 1, 2] and st["same_label"] == 1 and st["correct_all"] == 1 and st["flips"] == ["b"]
    assert abs(st["mean_pct"] - 100 * 5 / 6) < 1e-9


def test_gold_v2_is_split_into_dev_and_test(tmp_path):
    _write(tmp_path / "multi", [{"id": "d1", "grade": "correct"}, {"id": "t1", "grade": "incorrect"}], [])
    split = s.by_split(tmp_path / "multi", {"d1": "dev", "t1": "test"})
    assert split == {"dev": (1, 1), "test": (0, 1)}


def test_markdown_lists_every_judged_run(tmp_path):
    _write(tmp_path / "single", [{"id": "a", "grade": "correct", "cause": "none"}], [{"id": "a", "cost_usd": 0.0}])
    _write(tmp_path / "own_knowledge", [{"id": "a", "grade": "incorrect", "cause": "wrong_figure"}], [{"id": "a", "cost_usd": 0.0}])
    md = s.markdown(tmp_path, sample={"fb150": ["a"], "gold_v2_test": []}, splits={})
    assert "| single | 1 | 1 |" in md and "| own_knowledge | 1 | 0 |" in md
