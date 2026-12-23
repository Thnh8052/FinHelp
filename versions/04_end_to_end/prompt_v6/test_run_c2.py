"""run_c2.py: each side gets its own tool, nothing is asked twice, the cap holds. 0 API calls. FINHELP_DATA=<main folder> pytest test_run_c2.py"""
import asyncio
import json
import os

import pytest

if not os.environ.get("FINHELP_DATA"):
    pytest.skip("FINHELP_DATA is not set", allow_module_level=True)
os.environ.setdefault("SECRET_KEY", "test-only-secret-key-not-for-deployment")
import run_c2 as c  # noqa: E402

ROWS = [{"id": f"q{n}", "set": "fb", "question": "What was the ratio?", "gold": "2", "messages": [{"role": "system", "content": "s"}, {"role": "user", "content": f"Revenue 10 {n}"}], "closing": "s"}
        for n in range(45)]


@pytest.fixture
def sent(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "RESULTS", tmp_path)
    monkeypatch.setattr(c.v.settings, "CALC_FORM", False)
    monkeypatch.setattr(c.v.settings, "GENERATION_PROMPT", "v5")
    monkeypatch.setattr(c.v.e2e, "cost_usd", lambda usage: 0.01)
    seen = []

    async def fake(msgs, **kw):
        await asyncio.sleep(0)
        if msgs[-1]["role"] == "tool":
            return "The ratio is 2 [1]."
        seen.append((msgs[1]["content"], json.dumps(kw["tools"]), c.v.settings.GENERATION_PROMPT))
        form = "inputs" in seen[-1][1]
        args = {"inputs": [{"name": "a", "value": "4"}, {"name": "b", "value": "2"}], "expression": "a / b"} if form else {"expression": "4 / 2"}
        return {"content": "", "tool_calls": [{"id": "1", "function": {"name": "calculate", "arguments": json.dumps(args)}}]}

    monkeypatch.setattr(c.v.calculator, "chat_completion", fake)
    return seen


def test_each_side_gets_its_own_tool_and_nothing_is_asked_twice(sent):
    asyncio.run(c.live(ROWS, 100))
    assert len(sent) == 90 and {p for _, _, p in sent} == {"v6"}
    off, on = c.load(c.OFF), c.load(c.ON)
    assert len(off) == len(on) == 45
    assert all(r["tool_trace"][0]["result"]["value"] == 2 for r in (*off.values(), *on.values()))
    assert all("inputs" in r["tool_trace"][0]["arguments"] for r in on.values()) and not any("inputs" in r["tool_trace"][0]["arguments"] for r in off.values())
    asyncio.run(c.live(ROWS, 100))
    assert len(sent) == 90


def test_the_run_stops_at_the_cap(sent):
    asyncio.run(c.live(ROWS, 0.1))
    assert 10 <= len(sent) <= 18


def test_the_twelve_hard_questions_have_todays_prompt():
    rows = c.hard()
    assert len(rows) == 12
    assert all(r["closing"].startswith(c.v.generator.SYSTEM_V6) and r["messages"][0]["content"].startswith(c.v.generator.SYSTEM_V6) for r in rows)
