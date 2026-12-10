"""Tests for subst_trial.py: the owner-approved substitute rule (10/12) applied to SYSTEM_V5 at run time only. No API call."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import subst_trial as st  # noqa: E402

gen = st.phase_a.e2e.generator


def test_the_old_parenthesis_goes_and_the_new_rule_sits_after_the_missing_part_line():
    new = st.patched(gen.SYSTEM_V5)
    assert "(if you use a close substitute, name it as a substitute)" not in new
    assert 'silently replace it with another line item (see "When the excerpts are not enough").' in new
    head, tail = new.split("If part of what is needed is missing", 1)
    assert tail.index(st.NEW_RULE.strip()[:60]) < tail.index("If nothing in the excerpts is relevant")
    assert new.count("Do not base a yes/no, higher/lower, ranking or other verdict on a") == 1
    assert len(new) - len(gen.SYSTEM_V5) == len(st.NEW_RULE) + len(st.NEW_REF) - len(st.OLD_REF)


def test_the_tool_mode_prompt_still_builds_and_carries_the_rule():
    nt = gen._to_nt(st.patched(gen.SYSTEM_V5))
    assert "verdict needs the missing item" in nt


def test_apply_changes_what_build_messages_sends_and_restore_undoes_it():
    before = gen.SYSTEM_V5
    try:
        st.apply()
        msgs = gen.build_messages("[1] excerpt", "Did X rise?", False, [])
        assert "verdict needs the missing item" in msgs[0]["content"]
        assert "verdict needs the missing item" in gen.tool_messages(msgs)[0]["content"]
    finally:
        gen.SYSTEM_V5 = before


def test_vietnamese_rows_are_the_20_translated_finance_bench_questions():
    rows = st.vi_rows()
    fb = {r["financebench_id"]: r for r in st.phase_a.e2e.load_fb150()}
    assert len(rows) == 20 and all(r["financebench_id"] in fb for r in rows)
    assert all(r["question"] != fb[r["financebench_id"]]["question"] for r in rows)
    assert any("Vốn lưu động" in r["question"] or "vốn lưu động" in r["question"] for r in rows)


def test_each_arm_has_its_own_folder():
    assert st.out_dir("single", "subst") == HERE / "results" / "single_subst"
    assert st.out_dir("vi", "base") == HERE / "results" / "vi_base"
