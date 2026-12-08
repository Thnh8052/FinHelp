"""Answer mode "tool" (VT-12, owner 08/12/2026): the answer call with thinking off, prompt SYSTEM_V5_NT (calculations first, verdict last) and a
`calculate` tool the model must call on its first round. Measured on Gold v2: 180/200 against 181/200 with thinking on, answer call p95 6.96 s
against 19.98 s. No model here: the API replies are made up."""
import json

import httpx
import pytest

from app.core.config import settings
from app.modules.generation import calculator, generator, llm_client
from tests.test_llm_client_transport import MSG, api, calls, sse  # noqa: F401  (fixtures)


@pytest.fixture(autouse=True)
def v5(monkeypatch):
    monkeypatch.setattr(settings, "GENERATION_PROMPT", "v5")  # conftest sets v2 for the older tests; tool mode is built on v5


# ---------------------------------------------------------------- the prompt
def test_the_no_thinking_prompt_changes_only_the_answer_shape():
    nt = generator.SYSTEM_V5_NT
    assert "write in the order you work: calculations first,\n  verdict last." in nt
    assert "Never state a verdict, ranking, sign or direction (higher/lower, positive/negative, rose/fell) before the calculation." in nt
    assert "If a scope or source-mapping note is needed, give it first in one sentence.\n" not in nt  # the old shape-2 opener
    assert "  3. A metric derived from components for one period" not in nt
    for part in ("Using the excerpts", "When the excerpts are not enough", "Answer metadata", "Round percentages to one decimal"):
        assert nt.split(part)[1][:400] == generator.SYSTEM_V5.split(part)[1][:400]


def test_tool_messages_rewrite_the_system_message_and_add_the_calculation_lines_last():
    messages = generator.build_messages("ctx", "Doanh thu của Costco năm 2015 là bao nhiêu?", notes=["a note"])
    out = generator.tool_messages(messages)
    assert out[1] == messages[1] and messages[0]["content"].startswith("You are")  # the input is not changed
    assert "calculations first" in out[0]["content"] and "- a note" in out[0]["content"] and "LANGUAGE REQUIREMENT (VIETNAMESE)" in out[0]["content"]
    assert out[0]["content"].endswith(generator.CALC_LINES)


# ---------------------------------------------------------------- the tool
def test_the_tool_does_arithmetic_only_and_says_so_when_it_cannot():
    assert calculator.run_tool('{"expression": "(1,185 + 454) / 1,513"}') == {"value": 1.0832782551}
    assert calculator.run_tool('{"expression": "12.5% * 200"}') == {"value": 25.0}
    for bad in ('{"expression": "max(1, 2)"}', '{"expression": "2015-05-31 - 2015-01-31"}', '{"expression": "__import__(\'os\')"}', "not json"):
        assert calculator.run_tool(bad) == {"error": "cannot evaluate: only numbers with + - * / and brackets; compare values or order dates yourself"}
    assert "Only arithmetic" in calculator.TOOL["function"]["description"]


# ---------------------------------------------------------------- the loop
def _tool_reply(*exprs):
    return {"content": "", "tool_calls": [{"id": f"t{i}", "type": "function", "function": {"name": "calculate", "arguments": json.dumps({"expression": e})}}
                                          for i, e in enumerate(exprs)]}


@pytest.fixture
def fake(monkeypatch):
    sent, replies = [], []

    async def chat_completion(messages, **kw):
        sent.append({"messages": [dict(m) for m in messages], **kw})
        reply = replies.pop(0)
        text = reply["content"] if isinstance(reply, dict) else reply
        for i in range(0, len(text), 50):  # a stream: the content arrives in pieces of 50 characters
            if kw.get("on_delta"):
                kw["on_delta"](text[i:i + 50])
        return reply

    monkeypatch.setattr(calculator, "chat_completion", chat_completion)
    return sent, replies


async def test_the_first_round_must_call_the_tool_and_its_result_goes_back_to_the_model(fake):
    sent, replies = fake
    replies += ["<plan>parts: growth; periods: FY2022", _tool_reply("4,033 - 3,611"), {"content": "The answer [1].", "tool_calls": []}]
    shown = []
    assert await calculator.answer(MSG, purpose="answer", on_delta=shown.append) == "The answer [1]."
    plan_call, sent = sent[0], sent[1:]
    # the plan round sends the same tools as every round (tool_choice "none"): the prompt starts the same way, so the next round hits the API's cache
    assert plan_call["stop"] == ["</plan>"] and plan_call["tools"] == [calculator.TOOL] and plan_call["tool_choice"] == "none" and plan_call["thinking"] is False
    assert sent[0]["messages"][-1] == {"role": "assistant", "content": "<plan>parts: growth; periods: FY2022</plan>"}
    assert [s["tool_choice"] for s in sent] == ["required", None] and all(s["thinking"] is False and s["tools"] == [calculator.TOOL] for s in sent)
    assert sent[1]["messages"][-2]["tool_calls"][0]["id"] == "t0"
    assert sent[1]["messages"][-1] == {"role": "tool", "tool_call_id": "t0", "content": json.dumps({"value": 422.0})}
    assert shown == ["The answer [1]."] and all(s["stream"] for s in sent)  # a short text is held to the end of its round, then shown


async def test_after_the_last_tool_round_the_model_must_write_the_answer(fake):
    sent, replies = fake
    replies += ["<plan>parts: growth; periods: FY2022"] + [_tool_reply("1 + 1")] * calculator.MAX_TOOL_ROUNDS + [{"content": "Done.", "tool_calls": []}]
    assert await calculator.answer(MSG, purpose="answer") == "Done."
    assert len(sent) == calculator.MAX_TOOL_ROUNDS + 2 and sent[-1]["tool_choice"] == "none" and sent[-2]["tool_choice"] is None
    assert all(s["tools"] == [calculator.TOOL] for s in sent)


# ---------------------------------------------------------------- the API call
async def test_a_call_with_tools_sends_them_unstreamed_and_returns_the_whole_message(api, calls):  # noqa: F811
    tool_calls = _tool_reply("1 + 1")["tool_calls"]
    api.handler = lambda req: httpx.Response(200, json={"choices": [{"finish_reason": "tool_calls", "message": {"content": None, "tool_calls": tool_calls}}],
                                                       "usage": {"prompt_tokens": 9, "completion_tokens": 3}})
    msg = await llm_client.chat_completion(MSG, thinking=False, tools=[calculator.TOOL], tool_choice="required", purpose="answer")
    assert msg == {"content": "", "tool_calls": tool_calls}
    body = api.bodies[0]
    assert body["tools"] == [calculator.TOOL] and body["tool_choice"] == "required" and "stream" not in body and body["thinking"] == {"type": "disabled"}
    assert calls[0]["purpose"] == "answer" and calls[0]["finish_reason"] == "tool_calls" and calls[0]["prompt_tokens"] == 9


# ---------------------------------------------------------------- the mode
def test_the_answer_mode_is_think_unless_set():
    from app.core.config import Settings
    assert Settings.model_fields["ANSWER_MODE"].default == "think"


async def test_generate_answer_in_tool_mode_sends_the_no_thinking_prompt_through_the_calculator(monkeypatch):
    seen = {}

    async def answer(messages, **kw):
        seen["messages"], seen["kw"] = messages, kw
        return 'Revenue was **5**.\n<answer_meta>{"status": "answered", "short_answer": "5", "citations": [1]}</answer_meta>'

    async def thinking_call(*a, **kw):
        raise AssertionError("tool mode must not make the thinking call")

    monkeypatch.setattr(settings, "ANSWER_MODE", "tool")
    monkeypatch.setattr(generator.calculator, "answer", answer)
    monkeypatch.setattr(generator, "chat_completion", thinking_call)
    chunks = [{"document_id": "d1", "page": 3, "content": "Revenue was 5."}]
    out = await generator.generate_answer("What was revenue?", chunks)
    assert out.startswith("Revenue was **5**.") and "calculations first" in seen["messages"][0]["content"] and seen["kw"]["purpose"] == "answer"


async def test_the_trace_says_which_answer_mode_wrote_the_answer(monkeypatch):
    from tests.test_answer_notes import NIKE_BOTH
    from tests.test_input_policy import _orchestrator
    monkeypatch.setattr(settings, "ANSWER_MODE", "tool")
    orch, _ = _orchestrator(NIKE_BOTH, monkeypatch)
    r = await orch.execute_query("What was Nike's revenue?", "nb", document_ids=["d1", "d2"])
    assert r["trace"]["answer_mode"] == "tool"


async def test_text_written_before_a_tool_call_is_not_shown(fake):
    sent, replies = fake
    replies += ["<plan>parts: growth; periods: FY2022", _tool_reply("1 + 1"), {**_tool_reply("2 + 2"), "content": "Let me check."}, {"content": "Final [1].", "tool_calls": []}]
    shown = []
    assert await calculator.answer(MSG, purpose="answer", on_delta=shown.append) == "Final [1]."
    assert "".join(shown) == "Final [1]."


async def test_a_long_text_is_streamed_once_it_passes_the_hold(fake):
    sent, replies = fake
    long = "x" * (calculator.HOLD_CHARS + 150)
    replies += ["<plan>parts: growth; periods: FY2022", _tool_reply("1 + 1"), {"content": long, "tool_calls": []}]
    shown = []
    await calculator.answer(MSG, purpose="answer", on_delta=shown.append)
    assert "".join(shown) == long and len(shown) >= 2


async def test_a_streamed_call_with_tools_rebuilds_the_tool_calls_from_the_pieces(api, calls):  # noqa: F811
    def pieces(req):
        return httpx.Response(200, text=sse(
            {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "t0", "type": "function", "function": {"name": "calculate", "arguments": '{"expr'}}]}}]},
            {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": 'ession": "1 + 1"}'}}]}}]},
            {"choices": [{"delta": {}, "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 5, "completion_tokens": 2}}))
    api.handler = pieces
    shown = []
    msg = await llm_client.chat_completion(MSG, thinking=False, tools=[calculator.TOOL], stream=True, on_delta=shown.append, purpose="answer")
    assert msg == {"content": "", "tool_calls": [{"id": "t0", "type": "function", "function": {"name": "calculate", "arguments": '{"expression": "1 + 1"}'}}]}
    assert api.bodies[0]["stream"] is True and shown == [] and calls[0]["finish_reason"] == "tool_calls"


async def test_the_plan_is_kept_for_the_trace_and_never_shown(fake):
    sent, replies = fake
    replies += [{"content": "<plan>parts: growth", "tool_calls": []}, _tool_reply("1 + 1"), {"content": "Answer [1].", "tool_calls": []}]
    shown, plans = [], []
    token = calculator.PLANS.set(plans)
    try:
        await calculator.answer(MSG, purpose="answer", on_delta=shown.append)
    finally:
        calculator.PLANS.reset(token)
    assert plans == ["parts: growth"] and "".join(shown) == "Answer [1]." and sent[0]["purpose"] == "answer_plan"


async def test_a_reply_that_is_not_a_plan_is_dropped(fake):
    sent, replies = fake
    replies += ["Revenue was 5 [1].", _tool_reply("1 + 1"), {"content": "Answer [1].", "tool_calls": []}]
    assert await calculator.answer(MSG, purpose="answer") == "Answer [1]."
    assert sent[1]["messages"] == MSG and sent[1]["tool_choice"] == "required"


def test_the_calculation_lines_ask_for_a_hidden_plan_first():
    assert "Before anything else, write a short plan between <plan> and </plan>. The app removes it; the user never sees it." in generator.CALC_LINES


async def test_a_stop_sequence_goes_to_the_api(api):  # noqa: F811
    await llm_client.chat_completion(MSG, thinking=False, stop=["</plan>"])
    assert api.bodies[0]["stop"] == ["</plan>"]
