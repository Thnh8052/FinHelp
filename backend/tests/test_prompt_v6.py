"""Prompt v6 (owner approved 23/12/2026, docs/VERSION_4/PROMPT_V6_1_2026-12-23.md): 21 numbered rules, the calculator lines in a block of their own.
The default since 24/12 (owner), after 350 questions against v5: 314 right against 306. No model here: only the messages and a made-up client."""
import re

import pytest

from app.core.config import settings
from app.modules.generation import calculator
from app.modules.generation import generator as g
from app.modules.generation.answer_check import policy

EN, VI = "How much did Amazon's net income grow in 2018?", "Lợi nhuận ròng của Amazon năm 2018 tăng bao nhiêu phần trăm?"
CHUNKS = [{"document_id": "a.pdf", "page": 1, "content": "Net income 10,073"}]


@pytest.fixture(autouse=True)
def v6(monkeypatch):
    monkeypatch.setattr(settings, "GENERATION_PROMPT", "v6")


def test_v6_is_the_default():  # owner 24/12 (versions/04_end_to_end/prompt_v6/KET_QUA_LUOT_2_2026-12-24.md); conftest runs the other tests with v2
    assert type(settings).model_fields["GENERATION_PROMPT"].default == "v6"


def test_the_order_is_rules_notes_language_tools():
    system = g.tool_messages(g.build_messages("ctx", VI, notes=["Note A."]))[0]["content"]
    places = [system.index(x) for x in (g.SYSTEM_V6, "- Note A.", g.LANGUAGE_VI_V6, g.TOOL_LINES_V6)]
    assert places == sorted(places) and places[0] == 0 and system.endswith(g.TOOL_LINES_V6)
    english = g.tool_messages(g.build_messages("ctx", EN))[0]["content"]
    assert g.LANGUAGE_VI_V6 not in english and english.startswith(g.SYSTEM_V6) and english.endswith(g.TOOL_LINES_V6)


def test_no_line_of_v5_is_mixed_in():
    system = g.tool_messages(g.build_messages("ctx", VI, notes=["Note A."]))[0]["content"]
    for old in (g.CALC_LINES.strip(), g.CALC_LABEL_VI.strip(), g.LANGUAGE_VI_V5, g.LANGUAGE_VI_STRUCTURED, "Shape the answer to the question"):
        assert old not in system


def test_the_rules_are_numbered_1_to_21_and_the_rules_they_name_exist():
    assert [int(n) for n in re.findall(r"^(\d+)\. ", g.SYSTEM_V6, re.M)] == list(range(1, 22))
    rules = dict(re.findall(r"^(\d+)\. (.+)", g.SYSTEM_V6, re.M))
    assert "unless rule 10 applies" in rules["8"] and rules["10"].startswith("Compare like with like")
    assert rules["17"].startswith("Within rule 5,") and rules["5"].startswith("No investment advice")
    assert "The figures inside one formula must cover the same period and scope, unless the question asks for a share of a total." in g.SYSTEM_V6
    assert "12. Give a reason for a figure or a change only if the excerpts state it." in g.SYSTEM_V6
    assert "Name a highest, a lowest or a main contributor only when the figures of all candidates are there." in g.SYSTEM_V6
    for tag in ("sources", "figures", "answer", "metadata"):
        assert g.SYSTEM_V6.count(f"<{tag}>") == g.SYSTEM_V6.count(f"</{tag}>") == 1


def test_no_part_of_the_answer_has_a_sentence_count():
    # owner, 22/12 and 23/12: say what a part holds, never how many sentences it has (short_answer is a field of the interface, not a part)
    rules = g.SYSTEM_V6.split("<metadata>")[0]
    assert not re.search(r"\b(one|two|three|\d)( or (two|three))? (short )?sentences?\b", rules)


def test_the_seven_edits_of_the_haiku_trial_are_in():
    # versions/04_end_to_end/prompt_v6/HAIKU_THU.md section 3, approved 23/12
    for text in ("when it has several common versions, say which one you used.", "give just that answer, as a list or table when several items are asked for, and stop there.",
                 "If it already answers the question, stop there.", "With a table, the table holds the inputs and results, and no steps are written.",
                 "answer each thing that was asked, in the order it was asked", "If the question asks how the business or a measure should be seen (strong, stable, useful), take a side",
                 "saying them once is enough for a list or for an answer about one company"):
        assert text in g.SYSTEM_V6


def test_the_edits_of_the_second_haiku_round_are_in():
    # HAIKU_THU.md section 5c, approved 23/12: one side printed, a change explained by the size of an item in one period
    for text in ("or only one side is printed, calculate every side with one formula when its figures are in the excerpts", "weigh each item by how much it changed between the two periods, not by its size in one of them."):
        assert text in g.SYSTEM_V6


def test_a_return_or_a_turnover_uses_the_average_balance():
    # HAIKU_THU.md section 18, approved 23/12: the same kind of question got the average balance in 5 answers and the closing one in 2
    rule = dict(re.findall(r"^(\d+)\. (.+)", g.SYSTEM_V6, re.M))["9"]
    assert ("For a return (on assets, equity or capital) or a turnover ratio (including its form in days), use the average of the opening and closing balances "
            "when both are in the excerpts, otherwise the closing balance.") in rule
    assert rule.index("say which one you used.") < rule.index("For a return") < rule.index("If the question names a ratio or score")


def test_the_conclusion_may_give_its_results_again_but_not_the_rest():
    # HAIKU_THU.md section 7c: "key results in bold" and "repeat nothing already said" could not both be followed (15 of 31 reports)
    assert "does not repeat anything already said" not in g.SYSTEM_V6
    for text in ("giving each key result once, in **bold**", "It does not list the inputs or the steps again, and a missing figure or a limit already named above is not named again."):
        assert text in g.SYSTEM_V6


def test_the_conclusion_has_no_label_and_the_tool_is_never_named():
    # a "Conclusion" label in 20 of 81 Haiku answers and 16 of 23 DeepSeek ones; "calculated with the tool" in 3 of 81
    assert "- The conclusion, as plain text with no label or heading: answer each thing" in g.SYSTEM_V6
    assert "Never mention the tool in the answer" in g.TOOL_LINES_V6


def test_the_model_is_told_to_check_the_signs_before_it_calculates():
    """24/12: "- capital spending" with the printed "(5,207)" added it; 0 of 3 right without the sentence, 3 of 3 with it (versions/04_end_to_end/prompt_v6/RULE_NHAC_DAU.md)."""
    assert "keep the sign it returns. Before calling it, check the signs: a figure printed in brackets is negative. Never mention" in g.TOOL_LINES_V6


def test_a_verdict_follows_from_a_measure_and_its_usual_level():
    # section 7a: "take a side" without saying against what gave both verdicts on the same figure
    for text in ("a clear yes or no, in the conclusion.", "its figure and the level usually read as high or low, and let the verdict follow from that comparison.", "If the question names the measure, judge by that one"):
        assert text in g.SYSTEM_V6


def test_the_rule_for_a_change_also_reaches_the_closing_conversation():
    closing = g.tool_messages(g.build_messages("ctx", EN), tools=False)[0]["content"]
    assert "A change is the later value minus the earlier one" in closing and "percentage points" in closing
    assert "later value" not in g.TOOL_LINES_V6  # said once


async def test_tool_mode_runs_and_the_closing_conversation_has_no_tool_lines(monkeypatch):
    seen = {}

    async def fake(messages, **kw):
        seen.update(kw, messages=messages)
        return 'It grew.\n<answer_meta>{"status": "answered", "short_answer": "It grew.", "citations": [1]}</answer_meta>'

    monkeypatch.setattr(calculator, "answer", fake)
    monkeypatch.setattr(settings, "ANSWER_MODE", "tool")
    await g.generate_answer(VI, CHUNKS)
    assert seen["messages"][0]["content"].endswith(g.TOOL_LINES_V6)
    assert "`calculate`" not in seen["closing_system"] and "<tools>" not in seen["closing_system"] and seen["closing_system"].endswith(g.LANGUAGE_VI_V6)


async def test_an_empty_answer_becomes_the_not_found_reply(monkeypatch):
    async def fake(messages, **kw):
        return ""

    monkeypatch.setattr(calculator, "answer", fake)
    monkeypatch.setattr(settings, "ANSWER_MODE", "tool")
    text, meta = g.split_answer(await g.generate_answer(EN, CHUNKS))
    assert meta["status"] == "not_found" and text


def test_the_metadata_block_is_never_shown_even_when_it_is_missing():
    text, meta = g.split_answer('It was **10** [1].\n<answer_meta>{"status": "answered", "short_answer": "10", "citations": [1]}</answer_meta>')
    assert text == "It was **10** [1]." and meta["valid"]
    assert g.split_answer("It was **10** [1].")[1]["valid"] is False  # read as a structured prompt, not as an old one


def test_every_rule_repeated_word_for_word_is_blocked():
    lines = [l for block in (g.SYSTEM_V6, g.TOOL_LINES_V6, g.LANGUAGE_VI_V6) for l in block.splitlines() if len(re.findall(r"\w+", l)) >= policy.N]
    assert len(lines) >= 25 and [l for l in lines if not policy.leaked(l)] == []


@pytest.mark.parametrize("said", ["The information was not found in the selected reports.", "No reason was found in the excerpts.",
                                  "The sides are not fully comparable because one is net and the other gross.",
                                  "The figures of all segments were not found, so the one that dragged growth cannot be named.",
                                  "The earlier value is negative, so only the amount of the change is given.",
                                  "Không tìm thấy lý do trong các đoạn trích."])
def test_a_sentence_the_rules_ask_for_is_not_taken_for_a_leak(said):
    assert not policy.leaked(said)


def test_the_notes_are_not_put_above_the_rules():
    # 23/12: a note can be wrong, and without the sentence every right note was still followed (12 questions, HAIKU_THU.md section 24)
    assert "win over" not in g.SYSTEM_V6


def test_an_answer_is_in_one_language_and_speaks_of_documents(monkeypatch):
    # 23/12, the owner: one language per answer, but a Vietnamese answer gives the printed English name of a line item once, in brackets; the user knows documents, not excerpts (62 of 344 English answers said "excerpts")
    assert "with the printed English name in brackets once, where it first appears: Lợi nhuận hoạt động (Operating income)" in g.LANGUAGE_VI_V6
    assert "write Vietnamese only, as an exception to rule 14" in g.LANGUAGE_VI_V6
    # the reminder right before the question names the parts that kept slipping into English; v5 keeps its own line
    question = "Chi tiêu vốn của 3M năm 2018 là bao nhiêu?"
    monkeypatch.setattr(settings, "GENERATION_PROMPT", "v6")
    user = g.build_messages("[1] x", question)[1]["content"]
    assert user.endswith(g.QUESTION_VI_V6 + question) and "kèm tên tiếng Anh trong ngoặc một lần ở chỗ xuất hiện đầu tiên" in g.QUESTION_VI_V6
    monkeypatch.setattr(settings, "GENERATION_PROMPT", "v5")
    assert g.build_messages("[1] x", question)[1]["content"].endswith(f"ngay từ câu đầu tiên): {question}")
    assert 'Call the sources "tài liệu", never "excerpt" or "đoạn trích".' in g.LANGUAGE_VI_V6
    rule = re.search(r"^14\. (.+)", g.SYSTEM_V6, re.M).group(1)
    assert "line items" in rule and rule.endswith('Call the sources "the documents", never "the excerpts".')
