"""The calculation line written by code: units, rounding, labels. No API, no data."""
import json

import pytest
from proto_cach_tinh import block


def shown(expression, value, vi=False, **inputs):
    ins = [dict(name=n, value=x[0], label=x[1]) if isinstance(x, tuple) else dict(name=n, value=x) for n, x in inputs.items()]
    out = block({"tool_trace": [{"name": "calculate", "arguments": json.dumps({"inputs": ins, "expression": expression}), "result": {"value": value}}]}, vi)
    return out[0].rsplit(" = ", 1)[1] if out else None


@pytest.mark.parametrize("expression, value, inputs, want", [
    ("a / b * 100", 30.7963, dict(a="4", b="3"), "**30.80%**"),
    ("(a - b) / b * 100", -9.96, dict(a="4", b="3"), "**-9.96%**"),
    ("(a / b - 1) * 100", 13.227, dict(a="4", b="3"), "**13.23%**"),
    ("a / b - 1", 0.63589, dict(a="4", b="3"), "**63.59%**"),
    ("(a / b) ** (1 / 3) - 1", 0.05, dict(a="4", b="3"), "**5.00%**"),
    ("a / b * 100 - c / d * 100", 3.0706, dict(a="4", b="3", c="1", d="2"), "**3.07 percentage points**"),
    ("(a / b - c / d) * 100", 0.6353, dict(a="4", b="3", c="1", d="2"), "**0.64 percentage points**"),
    ("a - b", 0.004, dict(a="27.1%", b="26.7%"), "**0.40 percentage points**"),
    ("(a - b) * 100", 3.1, dict(a="8.5%", b="5.4%"), "**3.10 percentage points**"),
    ("a - b", 0.4, dict(a=("27.1", "Operating margin, FY2019 (%)"), b=("26.7", "Operating margin, FY2018 (%)")), "**0.40 percentage points**"),
    ("(a + b) / 2", 0.27, dict(a="27.1%", b="26.7%"), "**27.00%**"),
    ("a * b", 250, dict(a="1,000", b="25%"), "**250**"),
    ("a / b", 1.5671, dict(a="4", b="3"), "**1.5671**"),
    ("a - b", -247, dict(a="1,066", b="1,313"), "**-247**"),
])
def test_the_unit_of_the_result(expression, value, inputs, want):
    assert shown(expression, value, **inputs) == want


def test_the_unit_is_in_the_language_of_the_question():
    assert shown("a - b", 0.004, True, a="27.1%", b="26.7%") == "**0.40 điểm phần trăm**"


def test_a_figure_on_its_own_is_no_calculation():
    assert shown("a", 9455123, a="9,455,123") is None


def test_an_earlier_result_is_rounded_and_a_shared_unit_is_said_once():
    trace = lambda e, v, *i: [{"name": "calculate", "arguments": json.dumps({"inputs": list(i), "expression": e}), "result": {"value": v}}]
    x = lambda n, v, l: {"name": n, "value": v, "label": l}
    assert block({"tool_trace": trace("a - b", 3.0706, x("a", "8.5189768977", "Margin of A (%)"), x("b", "5.4483944318", "Margin of B (%)"))}) == [
        "- Margin of A − Margin of B = 8.52 − 5.45 = **3.07 percentage points**"]
    assert block({"tool_trace": trace("a - b", -247, x("a", "1,066", "Net sales, 2023 (USD millions)"), x("b", "1,313", "Net sales, 2022 (USD millions)"))}) == [
        "- Net sales, 2023 − Net sales, 2022 = 1,066 − 1,313 = **-247** (USD millions)"]
    assert block({"tool_trace": trace("a / b", 2, x("a", "4", "Cash (USD millions)"), x("b", "2", "Debt (USD millions)"))}) == ["- Cash ÷ Debt = 4 ÷ 2 = **2**"]
