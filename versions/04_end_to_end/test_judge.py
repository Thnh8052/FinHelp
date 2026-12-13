"""Tests for judge.py: the LLM judge (gpt-6-luna) on the production multi-doc answers, with the machine grader as cross-check. No network: the HTTP call is faked."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE), str(HERE.parent)):
    if p not in sys.path:
        sys.path.insert(0, p)

import judge  # noqa: E402

GOLD = {"financebench_id": "q1", "question": "What was X's revenue in FY2019?", "answer": "X's FY2019 revenue was $1,000 million.",
        "justification": "Sources: s1 page 20.", "behavior": "answer",
        "answer_spec": "{'answer_type': 'multi_value', 'values': {'revenue_fy2019_musd': 1000.0}}"}
ABSTAIN = {"financebench_id": "q2", "question": "What was X's revenue in FY2030?", "answer": "The reports do not cover FY2030.",
           "justification": "", "behavior": "not_available", "answer_spec": "{'answer_type': 'abstain'}"}


def rec(id_, text, status="answered", outcome="accepted"):
    return {"id": id_, "answer_shown": text, "answer_raw": text + '\n\n<answer_meta>{"status": "answered"}</answer_meta>', "status": status, "outcome": outcome}


def fake_post(replies):
    calls = []

    def post(payload):
        calls.append(payload)
        content = replies.pop(0)
        return {"choices": [{"message": {"content": content}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}
    return post, calls


def test_messages_carry_question_gold_justification_and_the_shown_answer():
    msgs = judge.messages(GOLD, rec("q1", "Revenue was USD 1.0 billion."))
    user = msgs[1]["content"]
    for part in (GOLD["question"], GOLD["answer"], "Sources: s1 page 20.", "Revenue was USD 1.0 billion.", "revenue_fy2019_musd", "answer"):
        assert part in user
    assert "<answer_meta>" not in user
    assert msgs[0]["content"] == judge.SYSTEM


def test_payload_uses_luna_low_effort_json():
    p = judge.payload(judge.messages(GOLD, rec("q1", "x")))
    assert p["model"] == "gpt-6-luna" and p["reasoning_effort"] == "low" and p["response_format"] == {"type": "json_object"}


def test_three_labels_only_and_a_bad_label_is_retried():
    post, calls = fake_post(['{"grade": "partial", "note": "n"}', '{"grade": "correct", "note": "fee matches"}'])
    out = judge.judge_one(GOLD, rec("q1", "x"), post, sleep=lambda s: None)
    assert out["grade"] == "correct" and out["note"] == "fee matches" and out["error"] == "" and len(calls) == 2
    assert set(judge.LABELS) == {"correct", "incorrect", "not_answered"}


def test_cost_from_usage():
    post, _ = fake_post(['{"grade": "incorrect", "note": "n"}'])
    out = judge.judge_one(GOLD, rec("q1", "x"), post, sleep=lambda s: None)
    assert abs(out["usd"] - (1000 * judge.PRICE["in"] + 100 * judge.PRICE["out"])) < 1e-12


def test_machine_grade_reads_a_string_spec_and_fixed_replies_count_as_not_found():
    assert judge.machine_grade(GOLD, rec("q1", "Revenue was $1,000 million.")) is True
    assert judge.machine_grade(GOLD, rec("q1", "Revenue was $700 million.")) is False
    fixed = rec("q2", "The selected sources do not seem to contain this information.", status=None, outcome="fixed_reply")
    assert judge.machine_grade(ABSTAIN, fixed) is True


def test_disagreement_when_judge_and_machine_differ():
    assert judge.disagrees("correct", False) and judge.disagrees("incorrect", True) and judge.disagrees("not_answered", True)
    assert not judge.disagrees("correct", True) and not judge.disagrees("incorrect", False)


def test_run_is_resumable_and_stops_at_the_cap(tmp_path):
    out = tmp_path / "judge.jsonl"
    out.write_text(json.dumps({"id": "q1", "grade": "correct", "note": "", "usd": 0.0, "error": ""}) + "\n", encoding="utf-8")
    golds = {"q1": GOLD, "q2": ABSTAIN}
    recs = [rec("q1", "a"), rec("q2", "b")]
    post, calls = fake_post(['{"grade": "correct", "note": "says not covered"}'])
    judge.run(golds, recs, out, post, cap=1.0, workers=1, sleep=lambda s: None)
    assert len(calls) == 1 and calls[0]["messages"][1]["content"].count(ABSTAIN["question"]) == 1
    got = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    assert [g["id"] for g in got] == ["q1", "q2"]
    post2, calls2 = fake_post([])
    out2 = tmp_path / "j2.jsonl"
    out2.write_text(json.dumps({"id": "q0", "grade": "correct", "usd": 5.0, "error": ""}) + "\n", encoding="utf-8")
    judge.run(golds, recs, out2, post2, cap=1.0, workers=1, sleep=lambda s: None)
    assert calls2 == []


def test_records_never_hold_the_key(tmp_path, monkeypatch):
    monkeypatch.setattr(judge, "api_key", lambda: "sk-SECRET")
    post, _ = fake_post(['{"grade": "correct", "note": "n"}'])
    out = tmp_path / "j.jsonl"
    judge.run({"q1": GOLD}, [rec("q1", "a")], out, post, cap=1.0, workers=1, sleep=lambda s: None)
    assert "sk-SECRET" not in out.read_text(encoding="utf-8")


def test_summary_counts_and_lists_disagreements():
    judged = {"q1": {"grade": "correct", "note": "ok"}, "q2": {"grade": "incorrect", "note": "figure given"}}
    md = judge.summary({"q1": GOLD, "q2": ABSTAIN}, {"q1": rec("q1", "Revenue was $1,000 million."), "q2": rec("q2", "It is not available.")}, judged)
    assert "correct | 1" in md and "incorrect | 1" in md
    assert "q2" in md.split("Disagreements")[1] and "q1" not in md.split("Disagreements")[1]


def test_prompt_asks_for_a_cause_and_says_unasked_figures_do_not_decide():
    for c in judge.CAUSES:
        assert c in judge.SYSTEM
    assert "the question does not ask for" in judge.SYSTEM
    assert set(judge.CAUSES) == {"none", "definition_differs", "wrong_figure", "wrong_conclusion", "missing_part",
                                 "wrong_company_or_period", "no_answer"}


def test_cause_is_stored_and_a_bad_cause_does_not_cost_a_retry():
    post, calls = fake_post(['{"grade": "incorrect", "cause": "definition_differs", "note": "net vs gross interest"}'])
    out = judge.judge_one(GOLD, rec("q1", "x"), post, sleep=lambda s: None)
    assert out["grade"] == "incorrect" and out["cause"] == "definition_differs" and len(calls) == 1
    post, calls = fake_post(['{"grade": "correct", "cause": "whatever", "note": "n"}'])
    out = judge.judge_one(GOLD, rec("q1", "x"), post, sleep=lambda s: None)
    assert out["grade"] == "correct" and out["cause"] == "" and len(calls) == 1


def test_summary_counts_causes_of_wrong_answers():
    judged = {"q1": {"grade": "incorrect", "cause": "definition_differs", "note": "a"},
              "q2": {"grade": "incorrect", "cause": "definition_differs", "note": "b"}}
    md = judge.summary({"q1": GOLD, "q2": ABSTAIN}, {"q1": rec("q1", "x"), "q2": rec("q2", "y")}, judged)
    assert "| definition_differs | 2 |" in md


FB = {"financebench_id": "fb1", "question": "What is 3M's FY2018 capex?", "answer": "$1577.00", "justification": "Cash flow statement."}


def test_finance_bench_gold_has_no_spec_so_no_machine_grade_and_the_message_still_builds():
    assert judge.machine_grade(FB, rec("fb1", "Capex was $1,577 million.")) is None
    user = judge.messages(FB, rec("fb1", "Capex was $1,577 million."))[1]["content"]
    assert "Expected behaviour: answer" in user and "$1577.00" in user and "Numeric check values (when present; the tolerance applies): none" in user


def test_summary_without_specs_has_no_machine_section():
    md = judge.summary({"fb1": FB}, {"fb1": rec("fb1", "x")}, {"fb1": {"grade": "incorrect", "cause": "wrong_figure", "note": "n"}})
    assert "incorrect | 1" in md and "Machine grader" not in md and "Disagreements" not in md


def test_configure_points_at_a_set_and_a_results_folder(tmp_path):
    old = (judge.SET, judge.ANSWERS, judge.JUDGED, judge.SUMMARY)
    try:
        judge.configure("fb150", tmp_path)
        assert judge.SET == "fb150" and judge.ANSWERS == tmp_path / "answers.jsonl"
        assert judge.JUDGED == tmp_path / "judge_luna.jsonl" and judge.SUMMARY == tmp_path / "judge_summary.md"
        assert judge.LOADERS["fb150"] is judge.load_fb150 and judge.LOADERS["gold_v2"] is judge.load_gold_v2
    finally:
        judge.SET, judge.ANSWERS, judge.JUDGED, judge.SUMMARY = old
