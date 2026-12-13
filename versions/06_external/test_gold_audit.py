"""Tests for gold_audit helpers: checking Gold v2 evidence and numbers against the source PDF text."""
from gold_audit import snippet_found, value_on_page, run_program, values_match


def test_snippet_found_tolerates_spacing_and_case():
    page = "Our annual fee for these\nmemberships is $55 in our U.S. and Canadian operations."
    assert snippet_found("Our annual fee for these memberships is $55 in our U.S. and Canadian operations", page)
    assert not snippet_found("Our annual fee for these memberships is $65 in our U.S. and Canadian operations", page)


def test_value_on_page_formats():
    page = "Net sales 116,199 113,666 Total revenue $ 1,234.5 (in millions) 91% renewal (3,456)"
    assert value_on_page(116199, "116,199", page)
    assert value_on_page(1234.5, None, page)
    assert value_on_page(91, "91%", page)
    assert value_on_page(-3456, None, page)          # parentheses = negative
    assert value_on_page(116.199, None, page)        # same digits, other scale (billions vs millions)
    assert not value_on_page(777, None, page)


def test_run_program_and_match():
    prog = "def calculate():\n    a, b = 55.0, 60.0\n    return {'chg': round((b - a) / a * 100, 2)}"
    out = run_program(prog)
    assert out == {"chg": 9.09}
    assert values_match(out, {"chg": 9.09}) == []
    assert values_match(out, {"chg": 9.5}) == ["chg"]
    assert values_match({"x": 1.0}, {"x": 1.0, "y": 2}) == ["y"]
