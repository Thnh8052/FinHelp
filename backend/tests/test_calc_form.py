"""C2: `calculate` as a form (settings.CALC_FORM, used with prompt v6). The model lists each figure by name with its printed value, or "missing", then writes the formula
with those names; code puts the values in and computes. A figure that is not there has a place to be said, instead of another line item taking its place."""
import json

import pytest

from app.core.config import settings
from app.modules.generation import calculator, tool_func
from app.modules.generation.calc_form import FORM_TOOL, run_form


def _call(expression, **values):
    return json.dumps({"inputs": [{"name": n, "value": v} for n, v in values.items()], "expression": expression})


@pytest.mark.parametrize("expression, values, value", [
    ("debt / assets * 100", {"debt": "1,400", "assets": "2,800"}, 50),
    ("cost / ((open + close) / 2)", {"cost": "101,065", "open": "8,456", "close": "8,908"}, 11.6407509791),
    ("a - b", {"a": "(312)", "b": "$88"}, -400),            # an accounting negative keeps its sign
    ("(a) + (b)", {"a": "350", "b": "50"}, 400),            # brackets around one name are brackets, not a negative
    ("sales * rate", {"sales": "1,000", "rate": "12.5%"}, 125),
    ("−a × 2 ÷ b", {"a": "10", "b": "4"}, -5),
    ("1,000 * a", {"a": "0.5"}, 500),
    ("net_income_FY2021 / net_income", {"net_income": "4", "net_income_FY2021": "8"}, 2),  # a name inside a longer name
    ("R&D_FY2020 / doanh_thu", {"R&D_FY2020": "1", "doanh_thu": "4"}, 0.25),
])
def test_the_code_fills_in_the_figures_and_computes(expression, values, value):
    assert run_form(_call(expression, **values))[0]["value"] == pytest.approx(value)


def test_the_filled_formula_is_kept_for_the_closing_conversation():
    assert run_form(_call("a / (b + 1)", a="1,400", b="(3)"))[1] == "1,400 / ((3) + 1)"


def test_a_missing_figure_stops_the_calculation_and_is_named():
    reply, filled = run_form(_call("revenue / receivables", revenue="6,840", receivables="missing"))
    assert "value" not in reply and "receivables" in reply["error"] and "missing" in reply["error"] and filled is None


def test_a_missing_figure_the_formula_does_not_use_is_only_noted():
    reply, _ = run_form(_call("a / b", a="4", b="2", c="Missing"))
    assert reply["value"] == 2 and "c" in reply["note"]


def test_the_reply_asks_to_explain_a_gap_once_and_keeps_it_in_the_conclusion():
    for expression, key in (("a / b", "error"), ("a / 2", "note")):
        said = run_form(_call(expression, a="4", b="missing"))[0][key]
        assert "explain this gap once, in the opening sentence" in said and "in the conclusion, only say in a few words what it leaves open" in said
        assert "tell the user which" not in said


@pytest.mark.parametrize("arguments, word", [
    (json.dumps({"expression": "1 + 1"}), "inputs"), ("not json", "inputs"), (json.dumps({"inputs": [], "expression": "1"}), "inputs"),
    (_call("a / b", a="4"), "b"),                          # used, not listed
    (_call("a", a="1.2 billion"), "scale"),
    (_call("a", a="about 4"), "a"), (_call("a", a="1 + 1"), "a"), (_call("a", a="2020-01-01"), "a"),
    (_call("a / 0", a="4"), "cannot"), (_call("a ** 9999", a="9"), "cannot"), (_call("__import__('os')", a="1"), "cannot"), (_call("a.real", a="1"), "cannot"),
    (_call("(a", a="1"), "cannot"), (_call("(" * 3000 + "a" + ")" * 3000, a="1"), "cannot"),
    (json.dumps({"inputs": [{"name": "a", "value": "1"}, {"name": "a", "value": "2"}], "expression": "a"}), "twice"),
])
def test_a_wrong_call_gets_a_reason_and_never_a_value(arguments, word):
    reply, filled = run_form(arguments)
    assert "value" not in reply and word in reply["error"] and filled is None


async def _run(monkeypatch, on, prompt="v6"):
    sent = []

    async def model(messages, **kw):
        sent.append({"tools": kw.get("tools"), "messages": list(messages)})
        if len(sent) == 1:
            args = _call("a / b", a="8", b="4") if on and prompt == "v6" else json.dumps({"expression": "8 / 4"})
            return {"content": "", "tool_calls": [{"id": "1", "function": {"name": "calculate", "arguments": args}}]}
        return "It is 2 [1]."

    monkeypatch.setattr(settings, "GENERATION_PROMPT", prompt)
    monkeypatch.setattr(settings, "CALC_FORM", on)
    monkeypatch.setattr(calculator, "chat_completion", model)
    answer = await calculator.answer([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], purpose="answer")
    return answer, sent


@pytest.mark.parametrize("prompt,on,form", [("v6", True, True), ("v6", False, False), ("v5", True, False), ("v5", False, False)])
async def test_the_form_goes_with_prompt_v6_only(monkeypatch, prompt, on, form):
    answer, sent = await _run(monkeypatch, on, prompt)
    assert answer == "It is 2 [1]." and json.loads(sent[1]["messages"][-1]["content"])["value"] == 2
    assert sent[0]["tools"] == ([FORM_TOOL, tool_func.COMPARE_TOOL] if form else tool_func.TOOLS)


def test_the_form_is_on_by_default():
    assert type(settings).model_fields["CALC_FORM"].default is True
