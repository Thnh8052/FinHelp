"""Two slips of the writing model that code puts right (Haiku trials of 23/12): the machine block without its <answer_meta> tag (about 26 of 727 answers: the
user saw a line of JSON, and "partial" was filed as "answered"), and a figure cited to an excerpt that does not print it while another one does."""
import pytest

from app.core.config import settings
from app.modules.generation import generator as g
from app.modules.generation.answer_check.citations import repoint

JSON = '{"status": "partial", "short_answer": "Not {all} found.", "citations": [3, 5]}'
TEXT = "The ratio cannot be calculated [3]."


@pytest.fixture(autouse=True)
def _v6(monkeypatch):
    monkeypatch.setattr(settings, "GENERATION_PROMPT", "v6")


@pytest.mark.parametrize("raw", [
    f"{TEXT}\n\n{JSON}", f"{TEXT}\n{JSON}\n", f"{TEXT}\n\n```json\n{JSON}\n```", f"{TEXT}\n\n```answer_meta\n{JSON}\n```\n", f"{TEXT}\n\n{JSON}</answer_meta>",
    f"{TEXT}\n\n<answer_meta>{JSON}</answer_meta>", f"{TEXT}\n\n```\n<answer_meta>{JSON}</answer_meta>\n```", f"{TEXT}\n\nanswer_meta\n{JSON}",
])
def test_the_machine_line_is_read_and_hidden_with_or_without_its_tag(raw):
    text, meta = g.split_answer(g.tagged(raw))
    assert text == TEXT
    assert (meta["status"], meta["valid"], meta["citations"], meta["short_answer"]) == ("partial", True, [3, 5], "Not {all} found.")


def test_a_broken_machine_line_is_hidden_too():
    text, meta = g.split_answer(g.tagged(f'{TEXT}\n\n{{"status": "partial", "short_answer": "a "quote" b"'))
    assert text == TEXT and not meta["valid"]


@pytest.mark.parametrize("raw", [TEXT, "", "The JSON field {\"status\": \"ok\"} is printed in the note [1].", "```\ncode {a}\n```\nend"])
def test_text_without_a_machine_line_is_untouched(raw):
    assert g.tagged(raw) == raw


def test_an_empty_code_frame_at_the_end_is_removed():
    assert g.tagged(f"{TEXT}\n\n```json\n```\n").strip() == TEXT


@pytest.mark.parametrize("tail", [f"\n\n{JSON}", f"\n\n```json\n{JSON}\n```", f"\n\n```answer_meta\n{JSON}\n```", f"\n<answer_meta>{JSON}</answer_meta>"])
@pytest.mark.parametrize("size", [1, 3, 7, 50])
def test_the_machine_line_is_never_streamed(tail, size):
    raw, sent = TEXT + tail, []
    feed = g.hold_meta(sent.append)
    for i in range(0, len(raw), size):
        feed(raw[i:i + size])
    assert "".join(sent).strip() == TEXT


def test_streaming_keeps_everything_else():
    raw, sent = "A {b} c\n{x}\n`code` \"status\"\n\n| a | b |\n|---|---|\n| 1 | 2 |\nEnd.", []
    feed = g.hold_meta(sent.append)
    for ch in raw:
        feed(ch)
    assert "".join(sent) == raw


# ---------------------------------------------------------------- a figure cited to the wrong excerpt
def _c(content, doc="a"):
    return {"document_id": doc, "content": content}


CHUNKS = [_c("| Total net revenues | 7,017 | 6,608 |"), _c("| Total net revenues | 8,086 | 6,489 |", "b"), _c("Total net revenues were 8,086", "b"), _c("| Assets | 18,668 |")]


def test_a_figure_goes_to_the_excerpt_that_prints_it():
    assert repoint("| Net revenues | 7,017 [1] | 8,086 [1] |", CHUNKS) == "| Net revenues | 7,017 [1] | 8,086 [2] |"
    assert repoint("It was **$8,086 million** [1].", CHUNKS) == "It was **$8,086 million** [2]."


@pytest.mark.parametrize("text", [
    "Revenue was 8,086 [2] and 7,017 [1].",          # right already
    "Revenue was 8,086 [3].",                        # another excerpt that prints it
    "Revenue rose from 7,017 to 8,086 [1][2].",      # one of the two prints it
    "The average is 8,682 [1].",                     # a result: printed nowhere
    "In 2020 [1] sales rose 45% [4].",               # a year, a short figure: found anywhere by chance
    "Revenue was $8.086 billion [2].",               # the same amount at another scale
    "Assets of 18,668 against sales of 7,017 [1].",  # the figure next to the citation is right
    "Revenue was 8,086 [9].",                        # points at nothing: reported by check_citations, not guessed
])
def test_a_citation_that_may_be_right_is_left_alone(text):
    assert repoint(text, CHUNKS) == text


def test_two_reports_print_the_figure_so_none_is_chosen():
    chunks = CHUNKS + [_c("8,086", "c")]
    assert repoint("It was 8,086 [1].", chunks) == "It was 8,086 [1]."
