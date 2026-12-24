"""Answer mode "tool" (VT-12, owner 08/12/2026): the answer call with thinking off, prompt SYSTEM_V5_NT (calculations first, verdict last) and a
`calculate` tool the model must call on its first round. Measured on Gold v2: 180/200 against 181/200 with thinking on, answer call p95 6.96 s
against 19.98 s. No model here: the API replies are made up."""
import json

import httpx
import pytest

from app.core.config import settings
from app.modules.generation import calculator, generator, llm_client, tool_func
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
    assert out[0]["content"].endswith(generator.CALC_LINES + generator.CALC_LABEL_VI)  # a Vietnamese question: the label line goes last


# ---------------------------------------------------------------- the tool
def test_the_tool_does_arithmetic_only_and_says_so_when_it_cannot():
    assert tool_func.run_tool('{"expression": "(1,185 + 454) / 1,513"}') == {"value": 1.0832782551}
    assert tool_func.run_tool('{"expression": "12.5% * 200"}') == {"value": 25}
    for bad in ('{"expression": "max(1, 2)"}', '{"expression": "2015-05-31 - 2015-01-31"}', '{"expression": "__import__(\'os\')"}', "not json"):
        assert tool_func.run_tool(bad) == {"error": tool_func.CANNOT}
    assert "Arithmetic only" in tool_func.TOOL["function"]["description"]


def test_the_compare_tool_ranks_numbers_and_dates_and_rejects_arithmetic():
    res = tool_func.run_compare(json.dumps({"items": [
        {"label": "investing", "value": "(3,611)"},
        {"label": "operating", "value": "4,033"},
        {"label": "financing", "value": "−4,554"},
    ]}))
    assert res["highest"] == "operating" and res["lowest"] == "financing"
    assert [r["label"] for r in res["descending"]] == ["operating", "investing", "financing"]
    assert [r["value"] for r in res["descending"]] == [4033, -3611, -4554]

    pct = tool_func.run_compare(json.dumps({"items": [{"label": "FedEx", "value": "6.85%"}, {"label": "Amcor", "value": "3.62%"}]}))
    assert pct["highest"] == "FedEx" and pct["descending"][0]["value"] == "6.85%"

    dates = tool_func.run_compare(json.dumps({"items": [
        {"label": "B", "value": "2015-05-31"}, {"label": "A", "value": "2015-01-31"}, {"label": "C", "value": "2015-08-30"},
    ]}))
    assert dates["earliest"] == "A" and dates["latest"] == "C" and dates["span_days"] == 211

    for bad in (
        json.dumps({"items": [{"label": "only_one", "value": "10"}]}),
        json.dumps({"items": [{"label": "A", "value": "10 + 5"}, {"label": "B", "value": "20"}]}),
        json.dumps({"items": [{"label": "A", "value": "6.85%"}, {"label": "B", "value": "0.036"}]}),
        json.dumps({"items": [{"label": "A", "value": "2015-05-31"}, {"label": "B", "value": "100"}]}),
        "not json",
    ):
        assert tool_func.run_compare(bad) == {"error": tool_func.CANNOT_COMPARE}


def _compare(*items, source=""):
    return tool_func.run_compare(json.dumps({"items": [{"label": label, "value": value} for label, value in items]}), source)


PFIZER = ("Trillium: total consideration of $2.0 billion, net of cash acquired. Array: the total fair value of consideration transferred was $11.2 billion "
          "($10.9 billion, net of cash acquired). Therachon: the total fair value of consideration transferred was $322 million, see pages 12, 5 and 2.")


def test_compare_converts_figures_whose_labels_name_different_scales():
    """14/12 trace of FinanceBench 02416: 2.0 and 11.2 (billions) were ranked below 322 (millions) as bare numbers."""
    res = _compare(("Trillium (USD billions)", "2.0"), ("Array (USD billions)", "11.2"), ("Therachon (USD millions)", "322"))
    assert [r["label"][:5] for r in res["descending"]] == ["Array", "Trill", "Thera"]
    assert [r["value"] for r in res["descending"]] == ["11.2 billion", "2 billion", "322 million"]
    vi = _compare(("A (triệu USD)", "900"), ("B (tỷ USD)", "2"), ("C (nghìn tỷ)", "1"))
    assert [r["label"][0] for r in vi["descending"]] == ["C", "B", "A"]


def test_compare_finds_the_scale_in_the_excerpts_when_the_model_gives_none():
    """The same question on 14/12 with another prompt: the scale was neither in the value nor in the label, only in the excerpts."""
    items = (("Trillium", "2.0"), ("Array", "11.2"), ("Therachon", "322"))
    assert [r["value"] for r in _compare(*items, source=PFIZER)["descending"]] == ["11.2 billion", "2 billion", "322 million"]
    converted = _compare(("Trillium", "2.0"), ("Array", "11.2"), ("Therachon", "0.322"), source=PFIZER)  # the model converted by itself: left alone
    assert [r["value"] for r in converted["descending"]] == [11.2, 2, 0.322]


def test_compare_trusts_the_excerpts_only_when_the_figure_is_always_printed_with_one_scale():
    segments = _compare(("Boeing segments", "5"), ("MGM segments", "2"), source="Boeing has 5 segments. A $5 million charge. MGM has $2 billion of debt.")
    assert segments["descending"] == [{"rank": 1, "label": "Boeing segments", "value": 5}, {"rank": 2, "label": "MGM segments", "value": 2}]
    # "11.2" is not "111.2", "11.25" or "11.2%"
    other = _compare(("A", "11.2"), ("B", "322"), source="111.2 billion, 11.25 billion, 11.2% and $322 million")
    assert other["highest"] == "B" and other["descending"][0]["value"] == 322


def test_compare_accepts_a_scale_written_in_the_value():
    assert _compare(("Array", "$11.2 billion"), ("Therachon", "322 million"), ("Trillium", "2,000 million"))["descending"][1]["label"] == "Trillium"
    assert _compare(("A", "900 triệu"), ("B", "2 tỷ"), ("C", "(3 tỷ)"))["highest"] == "B" and _compare(("A", "900 triệu"), ("B", "(3) tỷ"))["lowest"] == "B"
    assert _compare(("A", "0"), ("B", "5 million"), ("C", "1 billion"))["lowest"] == "A"  # zero needs no scale


def test_compare_tells_the_model_to_write_the_scale():
    # "Pass plain numbers" and the error "write every value with its own scale" said opposite things: 2.0 (billion) was ranked below 322 (million)
    text = tool_func.COMPARE_TOOL["function"]["description"]
    assert "each with its scale when the scales differ (322 million)" in text and "plain numbers" not in text
    value = tool_func.COMPARE_TOOL["function"]["parameters"]["properties"]["items"]["items"]["properties"]["value"]["description"]
    assert value == "Number as printed (e.g. '4,033', '(3,611)', '6.85%', '322 million') or ISO date 'YYYY-MM-DD'"


def test_compare_asks_for_the_scale_instead_of_guessing():
    assert _compare(("A", "5 million"), ("B", "7")) == {"error": tool_func.CANNOT_COMPARE_SCALE}
    assert _compare(("A (USD billions)", "11.2"), ("B (USD millions)", "322"), ("C", "40")) == {"error": tool_func.CANNOT_COMPARE_SCALE}
    assert _compare(("A", "11,2 tỷ"), ("B", "3 tỷ"))["descending"][0] == {"rank": 1, "label": "A", "value": "11.2 billion"}  # a decimal comma: never 112 (read since 24/12)


def test_compare_leaves_figures_of_one_scale_as_they_were():
    res = _compare(("Revenue FY2023 (USD millions)", "8,603"), ("Revenue FY2022 (USD millions)", "7,837"))
    assert [r["value"] for r in res["descending"]] == [8603, 7837]


def test_compare_reads_a_percent_sign_after_accounting_brackets():
    res = _compare(("Computing", "(6.4)%"), ("Entertainment", "9.0%"))
    assert res["highest"] == "Entertainment" and res["descending"][1]["value"] == "-6.4%"


async def test_the_compare_tool_is_given_the_excerpts_of_the_question(fake):
    call = {"id": "c1", "type": "function", "function": {"name": "compare", "arguments": json.dumps({"items": [
        {"label": "Array", "value": "11.2"}, {"label": "Therachon", "value": "322"}]})}}
    sent, replies = fake
    replies += [{"content": "", "tool_calls": [call]}, {"content": "Array [1].", "tool_calls": []}]
    await calculator.answer([{"role": "system", "content": "s"}, {"role": "user", "content": PFIZER}], purpose="answer")
    assert json.loads(sent[1]["messages"][-1]["content"])["highest"] == "Array"


def test_first_tool_choice_relaxes_to_auto_only_for_clearly_qualitative_questions():
    for qual in (
        "Who audited Costco and Walmart for FY2015?",
        "Where are Coca-Cola and PepsiCo incorporated?",
        "Name the reportable business segments of Microsoft in FY2021.",
        "When did PG&E file for Chapter 11 protection?",
        "What industry does Amcor primarily operate in?",
        "Is Boeing's business subject to cyclicality?",
        "Ai là đơn vị kiểm toán báo cáo tài chính của Costco năm 2015?",
        "Kể tên các phân khúc kinh doanh của Microsoft năm 2021.",
    ):
        assert calculator.first_tool_choice(qual) is None, qual
    for quant in (
        "What was Costco's revenue in FY2015?",
        "Which is more capital-intensive, FedEx in FY2023 or Amcor in FY2022?",
        "Is 3M a capital-intensive business based on FY2022 data?",
        "Has CVS Health paid dividends in Q2 FY2022?",
        "Did AMD report customer concentration in FY22?",
        "Among operating, investing and financing activities, which generated the highest net cash flow?",
        "Doanh thu của Amazon năm 2018 tăng bao nhiêu phần trăm?",
    ):
        assert calculator.first_tool_choice(quant) == "required", quant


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


# ---------------------------------------------------------------- the API call
async def test_a_call_with_tools_sends_them_unstreamed_and_returns_the_whole_message(api, calls):  # noqa: F811
    tool_calls = _tool_reply("1 + 1")["tool_calls"]
    api.handler = lambda req: httpx.Response(200, json={"choices": [{"finish_reason": "tool_calls", "message": {"content": None, "tool_calls": tool_calls}}],
                                                       "usage": {"prompt_tokens": 9, "completion_tokens": 3}})
    msg = await llm_client.chat_completion(MSG, thinking=False, tools=[tool_func.TOOL], tool_choice="required", purpose="answer")
    assert msg == {"content": "", "tool_calls": tool_calls}
    body = api.bodies[0]
    assert body["tools"] == [tool_func.TOOL] and body["tool_choice"] == "required" and "stream" not in body and body["thinking"] == {"type": "disabled"}
    assert calls[0]["purpose"] == "answer" and calls[0]["finish_reason"] == "tool_calls" and calls[0]["prompt_tokens"] == 9


# ---------------------------------------------------------------- the mode
def test_the_answer_mode_is_tool_unless_set():
    from app.core.config import Settings
    assert Settings.model_fields["ANSWER_MODE"].default == "tool"  # owner 08/12: tool mode on (VT-12 checks: 329 vs 332 of 370, p95 halved)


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


# ---------------------------------------------------------------- the loop (owner 08/12: version 3, no plan)
async def test_the_first_round_must_call_the_tool_and_its_result_goes_back_to_the_model(fake):
    sent, replies = fake
    replies += [_tool_reply("4,033 - 3,611"), {"content": "The answer [1].", "tool_calls": []}]
    shown = []
    assert await calculator.answer(MSG, purpose="answer", on_delta=shown.append) == "The answer [1]."
    assert [s["tool_choice"] for s in sent] == ["required", None] and all(s["thinking"] is False and s["tools"] == tool_func.TOOLS and s["stream"] for s in sent)
    assert sent[1]["messages"][-2]["tool_calls"][0]["id"] == "t0"
    assert sent[1]["messages"][-1] == {"role": "tool", "tool_call_id": "t0", "content": json.dumps({"value": 422})}
    assert shown == ["The answer [1]."]


# 19/12: after the last tool round the API got the tools with tool_choice "none" and the model wrote its next tool call as text; 2 of 350 answers of the
# final measurement reached the user as that markup (mdg_b08_003, mdg_sup_029). DeepSeek-V3 issue 1807: "none" skips the parser, it does not stop the call.
LEAK = ('<｜｜DSML｜｜ calls>\n<｜｜DSML｜｜ invoke name="calculate">\n<｜｜DSML｜｜ parameter name="expression" string="true">14,224 / 13,746</｜｜DSML｜｜ parameter>\n'
        '</｜｜DSML｜｜ invoke>\n</｜｜DSML｜｜ calls>')


async def test_after_the_last_tool_round_the_answer_is_written_in_a_conversation_without_tools(fake):
    sent, replies = fake
    replies += [_tool_reply("1 + 1", "7 / 0")] * calculator.MAX_TOOL_ROUNDS + ["Done."]
    asked = [{"role": "system", "content": "call the tools"}, {"role": "user", "content": "excerpts and question"}]
    assert await calculator.answer(asked, purpose="answer", closing_system="no tools here") == "Done."
    last = sent[-1]
    assert len(sent) == calculator.MAX_TOOL_ROUNDS + 1 and all(s["tools"] == tool_func.TOOLS and s["tool_choice"] != "none" for s in sent[:-1])
    assert not last.get("tools") and not last.get("tool_choice") and last["thinking"] is False and last["stream"]
    assert last["messages"][:2] == [{"role": "system", "content": "no tools here"}, asked[1]]
    assert all(m["role"] in ("system", "user") and not m.get("tool_calls") for m in last["messages"])
    assert last["messages"][-1]["content"].count("1 + 1 = 2") == 1 and "7 / 0" not in last["messages"][-1]["content"]  # each result once, no failed one


async def test_the_closing_conversation_keeps_the_question_and_every_comparison(fake):
    sent, replies = fake
    call = {"id": "c1", "type": "function", "function": {"name": "compare", "arguments": json.dumps({"items": [
        {"label": "Array", "value": "11.2 billion"}, {"label": "Therachon", "value": "322 million"}]})}}
    replies += [{"content": "", "tool_calls": [call]}] * calculator.MAX_TOOL_ROUNDS + ["Array [1]."]
    await calculator.answer([{"role": "system", "content": "s"}, {"role": "user", "content": PFIZER}], purpose="answer")
    closing = sent[-1]["messages"]
    assert closing[1]["content"] == PFIZER and '"highest": "Array"' in closing[-1]["content"]


async def test_a_tool_call_written_as_text_is_never_the_answer_nor_shown(fake):
    """DeepSeek also leaks now and then in a round that may call the tool: that round goes to the closing conversation."""
    sent, replies = fake
    replies += [_tool_reply("1 + 1"), {"content": LEAK, "tool_calls": []}, "Final [1]."]
    shown = []
    assert await calculator.answer(MSG, purpose="answer", on_delta=shown.append) == "Final [1]."
    assert "".join(shown) == "Final [1]." and not sent[-1].get("tools")


async def test_markup_after_a_long_text_is_not_streamed_either(fake):
    sent, replies = fake
    replies += [{"content": "x" * (calculator.HOLD_CHARS + 100) + LEAK, "tool_calls": []}, "Final [1]."]
    shown = []
    assert await calculator.answer(MSG, purpose="answer", on_delta=shown.append) == "Final [1]."
    assert calculator.TOOL_MARKUP not in "".join(shown) and "invoke" not in "".join(shown) and shown[-1] == "Final [1]."


async def test_the_production_path_never_streams_or_returns_the_markup(fake, monkeypatch):
    """generate_answer as the chat calls it: excerpts, streaming checks and the real loop; the model asks for a tool in every round."""
    from app.modules.chat import events
    sent, replies = fake
    replies += [_tool_reply("5 - 3")] * (calculator.MAX_TOOL_ROUNDS - 1) + [{"content": LEAK, "tool_calls": []}, "Revenue rose by **2** [1].\n"]
    shown = []
    monkeypatch.setattr(settings, "ANSWER_MODE", "tool")
    monkeypatch.setattr(events, "answer_sink", lambda: shown.append)
    chunks = [{"document_id": "d1", "page": 3, "content": "Revenue was 5 in 2021 and 3 in 2020."}]
    out = await generator.generate_answer("How much did revenue rise?", chunks)
    assert out == "Revenue rose by **2** [1].\n" and "DSML" not in "".join(shown) and "Revenue rose" in "".join(shown)
    assert "calculate` tool for every" not in sent[-1]["messages"][0]["content"] and "5 - 3 = 2" in sent[-1]["messages"][-1]["content"]


async def test_a_closing_text_that_is_still_a_tool_call_is_a_failed_answer(fake):
    sent, replies = fake
    replies += [{"content": LEAK, "tool_calls": []}, LEAK]
    shown = []
    with pytest.raises(llm_client.LLMUnavailableError):
        await calculator.answer(MSG, purpose="answer", on_delta=shown.append)
    assert shown == []



def test_the_closing_system_message_is_the_same_prompt_without_the_tool_lines():
    for question in ("How much did net income grow in 2018?", "Lợi nhuận ròng năm 2018 tăng bao nhiêu phần trăm?"):
        msgs = generator.build_messages("ctx", question)
        assert generator.tool_messages(msgs, tools=False)[0]["content"] == generator.tool_messages(msgs)[0]["content"].replace(generator.CALC_LINES, "")


async def test_text_written_before_a_tool_call_is_not_shown(fake):
    sent, replies = fake
    replies += [_tool_reply("1 + 1"), {**_tool_reply("2 + 2"), "content": "Let me check."}, {"content": "Final [1].", "tool_calls": []}]
    shown = []
    assert await calculator.answer(MSG, purpose="answer", on_delta=shown.append) == "Final [1]."
    assert "".join(shown) == "Final [1]."


async def test_a_long_text_is_streamed_once_it_passes_the_hold(fake):
    sent, replies = fake
    long = "x" * (calculator.HOLD_CHARS + 150)
    replies += [_tool_reply("1 + 1"), {"content": long, "tool_calls": []}]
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
    msg = await llm_client.chat_completion(MSG, thinking=False, tools=[tool_func.TOOL], stream=True, on_delta=shown.append, purpose="answer")
    assert msg == {"content": "", "tool_calls": [{"id": "t0", "type": "function", "function": {"name": "calculate", "arguments": '{"expression": "1 + 1"}'}}]}
    assert api.bodies[0]["stream"] is True and shown == [] and calls[0]["finish_reason"] == "tool_calls"


def test_the_calculation_lines_are_the_measured_ones_without_a_plan():
    assert generator.CALC_LINES.startswith("\n\nCalculations\n- Call the `calculate` tool for every calculated figure")
    assert "<plan>" not in generator.CALC_LINES and not hasattr(calculator, "PLANS")


def test_a_vietnamese_question_gets_the_vietnamese_calculation_label():
    """Live check 08/12: Vietnamese answers kept the English label "Calculation"; tool mode tells the model the Vietnamese word."""
    vi = generator.tool_messages(generator.build_messages("ctx", "Lợi nhuận ròng của Amazon năm 2018 tăng bao nhiêu phần trăm?"))[0]["content"]
    en = generator.tool_messages(generator.build_messages("ctx", "How much did Amazon's net income grow in 2018?"))[0]["content"]
    assert vi.endswith(generator.CALC_LINES + generator.CALC_LABEL_VI) and 'write the "Calculation" label as "Cách tính".' in generator.CALC_LABEL_VI
    assert en.endswith(generator.CALC_LINES) and "Cách tính" not in en


# ---------------------------------------------------------------- number format and currency notes (demo check 10/12: "4,346,0", "different currencies (both USD)")
def test_a_whole_result_reaches_the_model_without_a_decimal_tail():
    # json.dumps(4346.0) is "4346.0": copied without a reasoning step it became "4,346.0", in Vietnamese "4,346,0" (Gold v2: 57 of 200 tool answers)
    assert json.dumps(tool_func.run_tool('{"expression": "10,073 - 5,727"}')) == '{"value": 4346}'
    assert json.dumps(tool_func.run_tool('{"expression": "12.5% * 200"}')) == '{"value": 25}'
    assert json.dumps(tool_func.run_tool('{"expression": "(1,185 + 454) / 1,513"}')) == '{"value": 1.0832782551}'  # a fraction keeps its precision


def test_vietnamese_tool_answers_are_told_to_write_the_tool_values_in_english_format():
    assert "a period for decimals, never a comma" in generator.CALC_LABEL_VI
    assert generator.CALC_LABEL_VI.startswith('\n- The question is in Vietnamese: write the "Calculation" label as "Cách tính".')


def test_tool_answers_keep_currency_priming_out_of_the_answer_shape():
    # Tool mode (thinking off) echoed "different currencies" in Scope note / Notes and took USD thousands vs millions for a currency (11/12).
    # Keeping currency out of the opening note, table example and Notes leaves the single currency/scale rule in "Using the excerpts".
    nt = generator.SYSTEM_V5_NT
    assert nt.count("different\n  currencies") + nt.count("different currencies") == 1
    assert "If a period-mapping or source note is needed, give it first in one sentence. It states no result." in nt
    assert "Company A FY2025 (unit) | Company B FY2025 (unit)" in nt
    assert "Company A FY2025 (CAD million)" not in nt
    assert "presentation differences and breakdowns, in the question's language.\n" in nt
    assert "Different scales of the same\n  currency (such as thousands and millions) are a unit difference, not a currency difference" in nt
    # Thinking mode (SYSTEM_V5) stays unchanged (0 of 200 contradictions)
    assert "presentation differences, breakdowns and currency caveats" in generator.SYSTEM_V5
    assert "Company A FY2025 (CAD million)" in generator.SYSTEM_V5
    assert "are a unit difference, not a currency difference" not in generator.SYSTEM_V5
