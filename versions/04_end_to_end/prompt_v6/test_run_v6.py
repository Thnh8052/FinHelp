"""The measurement script: what it sends and how it decides. 0 API calls. Needs the main folder's data: FINHELP_DATA=<main folder> pytest test_run_v6.py"""
import asyncio
import json
import os
from pathlib import Path

import pytest

if not os.environ.get("FINHELP_DATA"):
    pytest.skip("FINHELP_DATA is not set", allow_module_level=True)
os.environ.setdefault("SECRET_KEY", "test-only-secret-key-not-for-deployment")
import run_v6 as v  # noqa: E402


def item(n=0):
    chunks = [{"document_id": "a.pdf", "page": 1, "content": "Revenue 10"}]
    req = {}
    for arm in v.ARMS:
        v.settings.GENERATION_PROMPT = arm
        req[arm] = {"chunks": chunks, "notes": [], "lang": "en", "messages": v.generator.build_messages("Revenue 10", "What was revenue?")}
    v.settings.GENERATION_PROMPT = "v5"
    return {"id": f"q{n}", "set": "fb", "question": "What was revenue?", "gold": {}, "seen": True, "req": req}


def test_the_notes_about_a_missing_company_are_the_ones_of_production():
    old = [v.OLD_NOTE + "Keurig, Dr, Pepper ...", "The selected reports do not show FY2015: say those figures are not in the selected sources, answer the rest, never use another year's figure instead."]
    notes = v.todays_notes(old, "Compare Keurig Dr Pepper and Nike in FY2015", ["Keurig", "Dr", "Pepper"])
    assert notes == v.input_policy.with_unlisted(old[1:], ["Keurig Dr Pepper"]) and len(notes) == 1
    assert v.todays_notes(["other"], "q", ["Amazon"]) == ["other"]  # the official run gave no such note: none is added


def test_the_two_prompts_get_the_same_question_and_excerpts():
    one = item()
    old, new = v.sent(one, "v5"), v.sent(one, "v6")
    assert old[0][1:] == new[0][1:] and old[0][0] != new[0][0] and old[2] != new[2]
    assert new[0][0]["content"] == v.generator.SYSTEM_V6 + v.generator.TOOL_LINES_V6 and new[1] == v.generator.SYSTEM_V6
    assert old[0][0]["content"] == v.generator.SYSTEM_V5_NT + v.generator.CALC_LINES


def test_an_answer_written_with_other_tool_texts_is_not_reused(monkeypatch):
    one = item()
    before = v.sent(one, "v5")[2]
    monkeypatch.setattr(v.calculator, "TOOLS", [{"type": "function", "function": {"name": "calculate", "description": "other words"}}])
    assert v.sent(one, "v5")[2] != before


def run(old, new):
    return {arm: dict(zip(("fb", "gold", "broken"), x)) for arm, x in (("v5", old), ("v6", new))}


@pytest.mark.parametrize("runs,verdict", [
    ([run((127, 177, 0), (118, 188, 0))], "stop"), ([run((127, 177, 0), (122, 171, 0))], "stop"),   # FinanceBench under 119; 11 below in total
    ([run((127, 177, 0), (125, 174, 0))], "pass"), ([run((127, 177, 0), (125, 173, 0))], "unclear"),  # 5 below is the limit, 6 is not
    ([run((127, 177, 0), (119, 185, 0))], "unclear"), ([run((127, 177, 0), (123, 185, 0))], "unclear"),  # 119 to 123: not stopped, not passed
    ([run((127, 177, 0), (128, 178, 1))], "unclear"),
    ([run((127, 177, 0), (125, 172, 0)), run((127, 177, 0), (127, 177, 0))], "pass")])
def test_the_rule(runs, verdict):
    assert v.decide(runs)[0] == verdict


def test_a_run_stops_at_the_cap_and_goes_on_where_it_stopped(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "RESULTS", tmp_path)

    async def fake(one, arm):
        return {"id": one["id"], "arm": arm, "key": v.sent(one, arm)[2], "answer_raw": "x", "error": None, "cost_usd": 0.5}

    monkeypatch.setattr(v, "ask", fake)
    items = [item(n) for n in range(3)]
    asyncio.run(v.run_live(items, 1, 1.0, concurrency=1))
    assert len(v.todo(items, 1)) == 4
    asyncio.run(v.run_live(items, 1, 9.0, concurrency=1))
    assert v.todo(items, 1) == [] and len(v.todo(items, 2)) == 6


def test_a_leaked_prompt_is_shown_as_the_fixed_reply():
    req = item()["req"]["v6"]
    ok = v.finish('Revenue was **10** [1].\n<answer_meta>{"status": "answered", "short_answer": "10", "citations": [1]}</answer_meta>', req)
    assert (ok["outcome"], ok["answer_shown"], ok["meta_valid"]) == ("accepted", "Revenue was **10** [1].", True)
    assert v.finish(v.generator.SYSTEM_V6[:600], req)["outcome"] == "blocked"


META = '\n<answer_meta>{"status": "answered", "short_answer": "10", "citations": [1]}</answer_meta>'


def test_an_unexpected_error_loses_neither_the_paid_answer_nor_the_other_questions(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "RESULTS", tmp_path)

    async def answer(msgs, **kw):
        return "Revenue was **10** [1]." + META

    def broken(raw, req):
        raise ValueError("boom")

    monkeypatch.setattr(v.calculator, "answer", answer)
    monkeypatch.setattr(v, "finish", broken)
    asyncio.run(v.run_live([item(0), item(1)], 1, 9.0))
    rec = v.load(1, "v6")["q0"]
    assert rec["answer_raw"].startswith("Revenue was") and "boom" in rec["finish_error"] and len(v.load(1, "v5")) == 2


def test_a_run_stops_after_five_failures_in_a_row(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "RESULTS", tmp_path)
    asked = []

    async def answer(msgs, **kw):
        asked.append(1)
        raise RuntimeError("no balance")

    monkeypatch.setattr(v.calculator, "answer", answer)
    asyncio.run(v.run_live([item(n) for n in range(10)], 1, 9.0, concurrency=1))
    assert len(asked) == 5 and len(v.todo([item(n) for n in range(10)], 1)) == 20


def test_the_calculator_calls_are_kept_with_their_own_answer(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "RESULTS", tmp_path)

    async def answer(msgs, **kw):
        arm = "6" if v.generator.SYSTEM_V6 in msgs[0]["content"] else "5"
        await asyncio.sleep(0.01)
        v.calculator.dispatch_tool("calculate", json.dumps({"expression": f"{arm} + 0"}), "")
        await asyncio.sleep(0.01)
        return "x" + META

    monkeypatch.setattr(v.calculator, "answer", answer)
    asyncio.run(v.run_live([item(n) for n in range(4)], 1, 9.0))
    for arm in v.ARMS:
        assert [r["tool_trace"][0]["result"] for r in v.load(1, arm).values()] == [{"value": int(arm[1])}] * 4


def test_an_empty_answer_is_the_not_found_reply_as_in_production(monkeypatch):
    async def answer(msgs, **kw):
        return ""

    monkeypatch.setattr(v.calculator, "answer", answer)
    rec = asyncio.run(v.ask(item(), "v6"))
    assert rec["empty"] is True and rec["status"] == "not_found" and rec["answer_shown"]


def test_a_pilot_can_name_its_questions():
    items = [{"id": "financebench_id_00499"}, {"id": "financebench_id_10499"}, {"id": "mdg_b01_007"}]
    assert [i["id"] for i in v.pick(items, "b01_007,_00499")] == ["financebench_id_00499", "mdg_b01_007"]
    for wrong in ("0499", "nothing"):  # two matches, no match: a paid run never guesses
        with pytest.raises(SystemExit):
            v.pick(items, wrong)


def test_each_prompt_is_asked_with_its_own_calculator(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "RESULTS", tmp_path)
    monkeypatch.setattr(v.settings, "GENERATION_PROMPT", "v5")
    seen = []

    async def model(msgs, **kw):
        await asyncio.sleep(0)
        if msgs[-1]["role"] == "tool":
            return "x" + META
        form = "inputs" in json.dumps(kw["tools"])
        seen.append((v.generator.SYSTEM_V6 in msgs[0]["content"], form))
        args = {"inputs": [{"name": "a", "value": "4"}], "expression": "a / 2"} if form else {"expression": "4 / 2"}
        return {"content": "", "tool_calls": [{"id": "1", "function": {"name": "calculate", "arguments": json.dumps(args)}}]}

    monkeypatch.setattr(v.calculator, "chat_completion", model)
    items = [item(n) for n in range(45)]
    asyncio.run(v.run_live(items, 1, 9.0))
    assert len(seen) == 90 and all(new == form for new, form in seen)
    assert all(len(r["tool_trace"]) == 1 and r["tool_trace"][0]["result"] == {"value": 2} for arm in v.ARMS for r in v.load(1, arm).values())
    assert v.todo(items, 1) == [] and v.settings.GENERATION_PROMPT == "v5"


def test_a_run_is_reported_without_a_grounding_judge(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "RESULTS", tmp_path)

    async def answer(msgs, **kw):
        return "Revenue was **10** [1]." + META

    monkeypatch.setattr(v.calculator, "answer", answer)
    monkeypatch.setattr(v.judge_mod, "api_key", lambda: "k")
    monkeypatch.setattr(v.judge_mod, "http_post", lambda key: None)
    monkeypatch.setattr(v.judge_mod, "judge_one", lambda gold, rec, post: {"id": rec["id"], "grade": "correct", "usd": 0.1})
    items = [item(n) for n in range(3)]
    asyncio.run(v.run_live(items, 1, 9.0))
    v.run_judge(items, 1, 9.0)
    got = v.score(items, 1, {})
    assert got["v6"]["fb"] == 3 and not list(tmp_path.rglob("grounding.jsonl")) and "grounded" not in got["v6"]


def test_the_answers_are_read_by_hand_without_the_name_of_their_side(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "RESULTS", tmp_path)

    async def answer(msgs, **kw):
        return "Revenue was **10** [1]." + META

    monkeypatch.setattr(v.calculator, "answer", answer)
    items = [{**item(n), "gold": {"answer": "10"}} for n in range(30)]
    asyncio.run(v.run_live(items, 1, 9.0))
    v.write_reading(items, 1)
    pages = sorted((tmp_path / "run1" / "read").glob("read_*.md"))
    text = "".join(p.read_text(encoding="utf-8") for p in pages)
    key = json.loads((tmp_path / "run1" / "read_key.json").read_text(encoding="utf-8"))
    assert len(pages) == 3 and len(key) == 60 and "v5" not in text and "v6" not in text
    assert sorted(key.values()) == sorted([f"q{n}", arm] for n in range(30) for arm in v.ARMS)
    halves = [{key[label][0] for label in list(key)[a:a + 30]} for a in (0, 30)]
    assert halves[0] == halves[1] == {f"q{n}" for n in range(30)}  # the two answers of a question are never read side by side
    with pytest.raises(SystemExit):
        v.write_reading(items, 1)  # grades point at these labels: never shuffled again


def test_the_several_report_questions_get_the_excerpts_of_todays_search():
    today = json.loads((v.HERE / "excerpts_today.json").read_text(encoding="utf-8"))
    rows = {r["financebench_id"]: r for r in v.e2e.load_gold_v2()}
    assert len(today) == 194 and v.settings.MULTIDOC_QUESTION_LANE_ALL is False
    for i in ("mdg_b02_008", "mdg_b15_012", "mdg_b18_012"):  # an excerpt less, a report less searched, no evidence to score
        req = v.requests("gold", rows[i], [])["v6"]
        assert [c["chunk_id"] for c in req["chunks"]] == today[i]["chunks"], i
    assert v.e2e._v4_rows()["mdg_b15_012"]["docs_searched"] == today["mdg_b15_012"]["docs"]


def test_the_judge_reads_the_three_loosened_sentences():
    said = v.judge_mod.messages({"question": "q", "answer": "a"}, {"answer_shown": "x"})[0]["content"]
    for new in ("Key facts are what the question asks for: its figures, its", "the question does not ask for may be missing.", "(also when it is calculated from rounded inputs)",
                'an answer whose figures differ because it uses another accepted definition is still "incorrect"; when its figures match, it is "correct".'):
        assert new in said
    assert len(said) - len(v.JUDGE_OLD) < 330 and "within 2 %" in said  # nothing else changed


def test_the_old_answers_are_graded_again_once(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(v, "RESULTS", tmp_path)
    monkeypatch.setattr(v.judge_mod, "api_key", lambda: "k")
    monkeypatch.setattr(v.judge_mod, "judge_one", lambda gold, rec, post: calls.append(rec["id"]) or {"id": rec["id"], "grade": "correct", "usd": 0.01})
    items = [{"id": "a", "set": "fb", "gold": {}}, {"id": "b", "set": "gold", "gold": {}}]
    monkeypatch.setattr(v, "official_answers", lambda: {i: {"id": i, "answer_shown": "x"} for i in "ab"})
    v.regrade_official(items, 1.0)
    v.regrade_official(items, 1.0)
    assert sorted(calls) == ["a", "b"] and set(v.official_grades()) >= {"a", "b"}
