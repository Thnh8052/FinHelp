"""Tests for multidoc_pool: candidate Multi-Doc-2025 questions for phase D of final_eval.md."""
from multidoc_pool import keep, needed_docs


def q(question, answer, subset="S4", companies=("AAA", "BBB"), years=("2024",)):
    return {"question": question, "answer": answer, "subset": subset, "companies": list(companies), "years_required": list(years)}


def test_numeric_cross_company_kept():
    assert keep(q("Compare the net income of AAA and BBB in FY2024.", "AAA $5.1B, BBB $3.2B"))


def test_excerpt_artefacts_dropped():
    assert not keep(q("Based solely on the provided text, compare revenue.", "AAA $1B"))
    assert not keep(q("Compare revenue of AAA and BBB.", "AAA $1B; BBB's provided content does not include revenue"))
    assert not keep(q("What word is present in FY2022 but absent in FY2024 regarding revenue?", "materially, 2022"))


def test_text_only_and_single_doc_dropped():
    assert not keep(q("How do AAA and BBB differ in strategy on revenue?", "AAA focuses on growth; BBB on cost"))
    assert not keep(q("What was AAA revenue?", "$1B", subset="S1", companies=("AAA",)))


def test_subsets_filter():
    s3 = q("How did AAA revenue trend from 2022 to 2024?", "$1B, $2B, $3B", subset="S3", companies=("AAA",), years=("2022", "2023", "2024"))
    assert keep(s3) and not keep(s3, subsets=("S4", "S5"))


def test_needed_docs():
    assert needed_docs(q("x", "1", subset="S5", years=("2022", "2024"))) == {("AAA", "2022"), ("AAA", "2024"), ("BBB", "2022"), ("BBB", "2024")}


def test_mislabelled_docs_dropped():
    r = q("Compare the net income of AAA and BBB in FY2024.", "AAA $5.1B, BBB $3.2B")
    assert keep(r, bad_docs={("CCC", "2024")}) and not keep(r, bad_docs={("BBB", "2024")})


def test_mislabelled_from_periods():
    from multidoc_pool import mislabelled
    rows = [{"doc": "AAA_2024", "fy_focus": "2024"}, {"doc": "BRK-B_2023", "fy_focus": "2022"}, {"doc": "DDD_2024", "fy_focus": ""}]
    assert mislabelled(rows) == {("BRK-B", "2023")}
