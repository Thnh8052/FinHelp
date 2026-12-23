"""Citation check, code only: every [n] an answer writes must point at an excerpt it was given.

Simplified 19/11 (owner: keep the final checks simple, report to the admin): the rules that guessed from the sentence which company, period or figure
a citation should cover were removed. On the 200 E2E planner answers of the week 12 audit, 10 of their 11 reports were false (a year named to
compare, "J&J" or "Sam's Club" not read as a company name, a total the answer adds up); a citation to an excerpt that does not exist is surely wrong.

repoint (23/12) does not guess from the sentence: it moves a citation only when its excerpt does not print the figure right before it, at any scale, and one
other report does, digit for digit.
"""
import re
from typing import Any, Dict, List, Sequence

from app.modules.generation.answer_check.amounts import find_amounts
from app.modules.generation.answer_check.numbers import _match, _printed

CITE = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")


def cited_numbers(answer: str) -> set:
    """The excerpt numbers an answer writes as [n] / [n, m] (the answer text only, without the v3 machine block)."""
    return {int(x) for m in CITE.finditer(answer) for x in re.split(r"\s*[,;]\s*", m.group(1))}


def check_citations(answer: str, chunks: Sequence[Dict[str, Any]], docs: Sequence[Any] = ()) -> Dict[str, List[int]]:
    """{"invalid": [n]}: the citations that point at no excerpt, in order of first appearance. `docs` is no longer read (kept for the callers)."""
    return {"invalid": sorted(n for n in cited_numbers(answer) if not 1 <= n <= len(chunks))}


# a grouped figure ("8,086", "7,017.5") and the single citation right after it, on the same line and in the same table cell
_CITED_FIGURE = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+(?:\.\d+)?)(?![\d]|[.,]\d)([^\d\[\]|\n]{0,22})\[(\d+)\](?!\s*\[)")


def repoint(answer: str, chunks: Sequence[Dict[str, Any]]) -> str:
    """The answer with each figure's citation on an excerpt that prints it: "8,086 [6]" becomes "8,086 [2]" when [6] does not hold 8,086 at any scale and
    the excerpts that print it all belong to one report (the first of them is taken). Two reports printing it: left alone, the right one is not known."""

    def fix(m: "re.Match[str]") -> str:
        figure, between, n = m.group(1), m.group(2), int(m.group(3))
        if not 1 <= n <= len(chunks) or len(re.sub(r"\D", "", figure).strip("0")) < 3:
            return m.group(0)
        printed = re.compile(rf"(?<![\d.,]){re.escape(figure)}(?!\d|[.,]\d)")
        cited = chunks[n - 1]
        if printed.search(cited.get("content", "")) or _match(find_amounts(figure)[0], _printed([cited])) is not None:
            return m.group(0)
        found = [i for i, c in enumerate(chunks, 1) if printed.search(c.get("content", ""))]
        if len({chunks[i - 1].get("document_id") for i in found}) != 1:
            return m.group(0)
        return f"{figure}{between}[{found[0]}]"

    return _CITED_FIGURE.sub(fix, answer)
