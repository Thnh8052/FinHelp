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


def test_the_unlisted_note_is_the_one_in_production():
    code = (v.CODE / "app/modules/chat/orchestrator.py").read_text(encoding="utf-8")
    text = v.unlisted_note("{them}")
    for part in ("No report of {them} is among the selected sources. Use what the excerpts say about {them}. If the question needs figures from ",
                 "{them}'s own report, say that they are missing for that reason."):
        assert part in text and part in code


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
    ([run((123, 177, 0), (113, 178, 0))], "stop"), ([run((123, 177, 0), (118, 171, 0))], "stop"), ([run((123, 177, 0), (121, 170, 0))], "next run"),
    ([run((123, 177, 0), (124, 177, 0))] * 3, "pass"), ([run((123, 177, 0), (122, 180, 0))] * 3, "fail"),
    ([run((123, 177, 0), (124, 176, 0))] * 3, "fail"), ([run((123, 177, 0), (124, 178, 1))] * 3, "fail"), ([run((118, 177, 0), (119, 178, 0))] * 3, "fail")])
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
