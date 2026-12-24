"""Faults found by reading the prompt, notes, calculator and output checks before the 350-question run (versions/04_end_to_end/prompt_v6/TRUOC_KHI_DO_2026-12-24.md)."""
import json

import pytest

from app.core.config import settings
from app.modules.generation import calculator, generator
from app.modules.generation.answer_check import policy
from app.modules.generation.calc_form import run_form
from app.modules.generation.tool_func import run_compare
from app.modules.query_router import input_policy, planner

EXCERPTS = "--- Excerpt [{}] (Document: d, Page: 1) ---\n{}"
VN = EXCERPTS.format(1, "Doanh thu 1.234.567 1.234 12.345.678 Tỷ lệ 12,5% 10,75%")
US = EXCERPTS.format(2, "Revenue 1,234,567 EPS 1.234 Ratio 12.55 and 0.75")


def form(expression, source="", **values):
    return run_form(json.dumps({"inputs": [{"name": n, "value": v} for n, v in values.items()], "expression": expression}), source)[0]


# ---------------------------------------------------------------- the leak check (K1, K4)
@pytest.mark.parametrize("sentence", [
    "Return on assets uses the average of the opening and closing balances [1].",
    "We use the average of the opening and closing balances for both companies [1].",
    "Amounts dated after the period end are scheduled or expected amounts as of the report's date, not results of those years [2].",
    "They are scheduled or expected amounts as of the report's date [2].",
])
def test_a_usual_sentence_of_finance_is_not_a_leaked_prompt(sentence):
    assert policy.leaked(sentence) == ""


def test_every_rule_of_the_answer_prompts_is_still_caught_alone():
    for system in (generator.SYSTEM_V5, generator.SYSTEM_V6):
        lines = [l for l in system.splitlines() if len(policy._WORDS.findall(l)) >= policy.N]
        assert len(lines) > 20 and [l for l in lines if not policy.leaked(l)] == []


# ---------------------------------------------------------------- "excerpts" is a word of ours (P2)
@pytest.mark.parametrize("written, shown", [
    ("It is not in the excerpts, so no ratio.", "It is not in the documents, so no ratio."),
    ("The excerpts give 5 [1].", "The documents give 5 [1]."),
    ("As excerpt [2] shows, an excerpt is short.", "As source [2] shows, a document is short."),
    ("Excerpts [2] and [3] agree.", "Sources [2] and [3] agree."),
    ("Không có trong các đoạn trích. Đoạn trích [3] nêu 5.", "Không có trong các tài liệu. Nguồn [3] nêu 5."),
])
def test_the_user_reads_documents_never_excerpts(written, shown):
    assert policy.wording(written, []) == shown


def test_the_word_stays_when_the_report_itself_prints_it():
    assert policy.wording("The excerpt of the agreement is Exhibit 10.", [{"content": "An excerpt of the agreement"}]) == "The excerpt of the agreement is Exhibit 10."


def test_the_streamed_answer_uses_the_same_word():
    sent = []
    feed = policy.checked_stream(sent.append, [], "en", lambda: sent.append("RETRACTED"))
    feed("It is not in the excerpts. Next")
    assert sent == ["It is not in the documents."]


# ---------------------------------------------------------------- one note for one gap (G1, G2), the whole name (G4)
def test_a_missing_company_and_a_missing_year_make_one_note():
    notes = input_policy.with_unlisted(["other", input_policy.PARTIAL_PERIOD_NOTE.format(wanted="FY2018")], ["Amazon"])
    assert len(notes) == 2 and notes[0] == "other"
    assert "No report of Amazon" in notes[1] and "do not show FY2018" in notes[1] and "never use another year's figure" in notes[1]
    assert "for that reason" not in notes[1]


def test_a_missing_company_alone_keeps_its_note():
    notes = input_policy.with_unlisted([], ["Amazon", "Tesla"])
    assert len(notes) == 1 and "No report of Amazon, Tesla" in notes[0] and "FY" not in notes[0] and "for that reason" not in notes[0]


@pytest.mark.parametrize("question, names, whole", [
    ("Compare Keurig Dr Pepper and PepsiCo", ["Keurig", "Dr", "Pepper"], ["Keurig Dr Pepper"]),
    ("Compare Johnson & Johnson with Apple", ["Johnson & Johnson"], ["Johnson & Johnson"]),
    ("Compare Apple, Tesla and Ford Motor", ["Tesla", "Apple", "Ford", "Motor"], ["Apple", "Tesla", "Ford Motor"]),
    ("Did Amazon or Netflix grow?", ["Amazon"], ["Amazon"]),
])
def test_the_words_of_one_name_stay_together(question, names, whole):
    assert planner.whole_names(question, names) == whole


# ---------------------------------------------------------------- the calculator form
@pytest.mark.parametrize("value, number", [("1.234.567", 1234567), ("1.234.567,8", 1234567.8), ("12,5%", 0.125), ("(1.234.567)", -1234567), ("10,75", 10.75),
                                           ("$(312)", -312), ("$ (312)", -312), ("US$1,200", 1200), ("CAD 20,604", 20604), ("1,200 USD", 1200), ("-$312", -312), ("(1.2)%", -0.012)])
def test_a_figure_is_read_as_the_report_prints_it(value, number):
    assert form("a + 0", a=value)["value"] == pytest.approx(number)


def test_one_mark_and_three_digits_is_read_as_the_report_that_prints_it():
    assert form("a + 0", VN, a="1.234")["value"] == 1234
    assert form("a + 0", US, a="1.234")["value"] == 1.234
    assert form("a + 0", VN, a="5.678")["value"] == 5.678  # printed nowhere: the model's own English number
    assert form("a + 0", VN, a="1,234")["value"] == 1234
    assert form("a + 0", a="1.234")["value"] == 1.234


def test_compare_reads_vietnamese_figures_too():
    got = run_compare(json.dumps({"items": [{"label": "A", "value": "1.234.567"}, {"label": "B", "value": "2.000.000"}]}))
    assert got["highest"] == "B" and got["descending"][1]["value"] == 1234567


def test_a_dash_is_asked_about_and_never_taken_for_zero():
    for dash in ("-", "—", "–"):
        reply = form("a + b", a="5", b=dash)
        assert "value" not in reply and "'0'" in reply["error"] and "'missing'" in reply["error"]


@pytest.mark.parametrize("expression, values", [
    ("cash_USDbn + receivables_USDm", {"cash_USDbn": "2.6", "receivables_USDm": "24,506"}),
    ("(cash_USDbn - debt_USDm) / 2", {"cash_USDbn": "2.6", "debt_USDm": "24,506"}),
    ("debt_USDbn / assets_USDm * 100", {"debt_USDbn": "2.6", "assets_USDm": "24,506"}),
    ("a_USDthousands - b_USDm", {"a_USDthousands": "2,600", "b_USDm": "24,506"}),
])
def test_figures_in_two_scales_are_not_put_together(expression, values):
    reply = form(expression, **values)
    assert "value" not in reply and "scale" in reply["error"]


@pytest.mark.parametrize("expression, values, value", [
    ("cash_USDbn * 1000 + receivables_USDm", {"cash_USDbn": "2.6", "receivables_USDm": "24,506"}, 27106),
    ("cash_USDbn + receivables_USDm / 1000", {"cash_USDbn": "2.6", "receivables_USDm": "24,506"}, 27.106),
    ("revenue_USDm / shares_m", {"revenue_USDm": "10", "shares_m": "5"}, 2),
    ("revenue_USDm / employees_thousands", {"revenue_USDm": "10", "employees_thousands": "5"}, 2),
    ("(a_USDm + b_USDm) / 2", {"a_USDm": "10", "b_USDm": "20"}, 15),
    ("a_USDm + b", {"a_USDm": "10", "b": "20"}, 30),
])
def test_a_right_change_of_scale_and_other_units_pass(expression, values, value):
    assert form(expression, **values)["value"] == pytest.approx(value)


def test_growth_over_several_years_can_be_calculated():
    assert form("((new / old) ** (1 / 3) - 1) * 100", new="1,331", old="1,000")["value"] == pytest.approx(10)
    assert form("((new / old) ^ (1 / 3) - 1) * 100", new="1,331", old="1,000")["value"] == pytest.approx(10)
    for bad in ("new ** 9999", "(old - new) ** (1 / 2)"):
        assert "value" not in form(bad, new="1,331", old="1,000")


# ---------------------------------------------------------------- what is missing is not lost (M8, K2)
def calling(monkeypatch, last, rounds):
    seen = []

    async def model(messages, **kw):
        seen.append(messages)
        if kw.get("tools") and len(seen) <= rounds:
            args = json.dumps({"inputs": [{"name": "cogs_FY2019", "value": "missing"}], "expression": "cogs_FY2019 / 2"})
            return {"content": "", "tool_calls": [{"id": "1", "function": {"name": "calculate", "arguments": args}}]}
        return last

    monkeypatch.setattr(settings, "GENERATION_PROMPT", "v6")
    monkeypatch.setattr(settings, "CALC_FORM", True)
    monkeypatch.setattr(calculator, "chat_completion", model)
    return seen


async def test_the_closing_conversation_knows_what_was_missing(monkeypatch):
    seen = calling(monkeypatch, "It is missing.", calculator.MAX_TOOL_ROUNDS)
    await calculator.answer([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], purpose="answer")
    assert "cogs_FY2019 is missing from the documents" in seen[-1][-1]["content"]


async def test_an_answer_with_a_gap_and_no_machine_block_is_partial(monkeypatch):
    calling(monkeypatch, "Cost of sales was not found in the documents [1].", 1)
    raw = await calculator.answer([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], purpose="answer")
    text, meta = generator.split_answer(raw)
    assert text == "Cost of sales was not found in the documents [1]." and meta["status"] == "partial" and meta["citations"] == [1]


async def test_the_models_own_machine_block_is_kept(monkeypatch):
    calling(monkeypatch, 'Fine [1].\n<answer_meta>{"status": "answered", "short_answer": "Fine.", "citations": [1]}</answer_meta>', 1)
    raw = await calculator.answer([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], purpose="answer")
    assert generator.split_answer(raw)[1]["status"] == "answered" and raw.count("<answer_meta>") == 1


# ---------------------------------------------------------------- P7: compared sides use the same kind of balance (owner, 24/12)
def test_rule_9_uses_one_kind_of_balance_for_every_side_compared():
    from app.modules.generation import generator
    rule = next(l for l in generator.SYSTEM_V6.splitlines() if l.startswith("9. "))
    assert ("otherwise the closing balance. When several sides are compared and one of them has only its closing balance, "
            "use the closing balance for all of them.") in rule
