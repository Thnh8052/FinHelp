"""Whole-system check 17/12: what the code rules read in a question. A follow-up that names a company and a year but no item, a quarter written without
its own year, a fiscal year in two digits, a counted figure that looks like a year. Vietnamese and English alike; no model is called."""
import pytest

from app.modules.query_router import catalog_route
from app.modules.query_router.input_policy import SourceInfo, decide
from app.modules.query_router.target_resolver import Filing
from app.modules.query_router.target_scope import ScopeDoc, decide_targets

KO, PEP = SourceInfo("The Coca-Cola Company", "10-K", 2022, None, "KO"), SourceInfo("PepsiCo, Inc", "10-K", 2022, None, "PEP")
HIST = [{"role": "user", "content": "Doanh thu của Coca-Cola năm 2022?"}, {"role": "assistant", "content": "43.004 triệu USD [1]"}]


def report(i, company, ticker, fy, quarter=None, end=None):
    form = "10-Q" if quarter else "10-K"
    return ScopeDoc(i, f"{company} {form} FY{fy}" + (f" Q{quarter}" if quarter else ""), {"entity": company, "aliases": [], "ticker": ticker},
                    Filing(i, company, form, fy, quarter, None, end or f"{fy}-{(quarter or 4) * 3:02d}-28"), [fy, fy - 1])


INTEL_Q = [report("q1", "Intel Corporation", "INTC", 2023, 1), report("q2", "Intel Corporation", "INTC", 2023, 2)]
KO_YEARS = [report("ko21", "The Coca-Cola Company", "KO", 2021), report("ko22", "The Coca-Cola Company", "KO", 2022)]


# ---------------------------------------------------------------- 1. a follow-up with a company and a year, its item left in the conversation
@pytest.mark.parametrize("message", [
    "Còn PepsiCo năm 2022 thì sao?", "PepsiCo 2022 thì sao?", "thế còn của PepsiCo năm 2022?", "Con PepsiCo nam 2022 thi sao?", "So với PepsiCo năm 2022 thì thế nào?",
    "And PepsiCo in 2022?", "What about PepsiCo in FY2022?", "What about PepsiCo in FY22?", "How does it compare with PepsiCo in 2022?", "Is it higher than PepsiCo in 2022?",
])
def test_a_follow_up_that_names_only_a_company_and_a_year_is_rewritten(message):
    assert decide(message, [KO, PEP], 2, HIST).action == "rewrite_followup"
    assert decide(message, [KO, PEP], 2).action != "rewrite_followup"  # nothing to complete it from


@pytest.mark.parametrize("message", [
    "Doanh thu PepsiCo năm 2022?", "Rủi ro chính của PepsiCo năm 2022 là gì?", "PepsiCo mua lại công ty nào năm 2022?",
    "Why did PepsiCo's margin fall in 2022?", "Who audited PepsiCo in 2022?", "How many people did PepsiCo employ in 2022?",
])
def test_a_complete_question_is_still_searched_as_typed(message):
    assert decide(message, [KO, PEP], 2, HIST).action == "proceed"


# ---------------------------------------------------------------- 3. quarters without their own year
@pytest.mark.parametrize("question,vi", [
    ("So sánh doanh thu quý 1 và quý 2 năm 2023 của Intel", True), ("Doanh thu quý 1 và 2 năm 2023 của Intel", True),
    ("Compare Intel's Q1 and Q2 2023 revenue", False), ("Intel revenue in the first and second quarters of 2023", False),
])
def test_one_year_written_after_two_quarters_belongs_to_both(question, vi):
    t = decide_targets(question, INTEL_Q, None, vi)
    assert sorted(t.document_ids) == ["q1", "q2"] and "Giả định" not in t.understood and "Assumed" not in t.understood


@pytest.mark.parametrize("question,vi", [("Doanh thu quý 1 của Intel?", True), ("What was Intel's Q1 revenue?", False)])
def test_a_quarter_without_a_year_takes_the_latest_report_of_that_quarter_and_lists_the_others(question, vi):
    old = report("old", "Intel Corporation", "INTC", 2022, 1)
    t = decide_targets(question, INTEL_Q + [old], None, vi)
    first, second = INTEL_Q[0], INTEL_Q[1]
    assert t.document_ids == ["q1"] and first.label in t.understood and old.label in t.understood and second.label not in t.understood
    assert not t.notes and "Assumed" not in t.understood and "Giả định" not in t.understood


def test_a_quarter_of_one_of_two_companies_is_not_given_to_the_other():
    nike = [report("n1", "NIKE, Inc", "NKE", 2023, 1), report("n2", "NIKE, Inc", "NKE", 2023, 2)]
    t = decide_targets("Compare Intel's Q1 2023 revenue with Nike's Q2 2023 revenue", INTEL_Q + nike, None, False)
    assert sorted(t.document_ids) == ["n2", "q1"]


# ---------------------------------------------------------------- 4. fiscal years in two digits
@pytest.mark.parametrize("phrase,year", [("FY22", 2022), ("fy 22", 2022), ("FY'22", 2022), ("fiscal '21", 2021), ("fiscal year 21", 2021), ("năm tài chính 22", 2022), ("FY98", 1998)])
def test_a_fiscal_year_in_two_digits_is_read(phrase, year):
    assert catalog_route.question_years(f"Coca-Cola revenue {phrase}?") == {year}


@pytest.mark.parametrize("text", ["revenue grew 22%", "the 22 stores", "latest FY 10-K", "fiscal 52 weeks", "năm tài chính 52 tuần", "FY 12.5% growth", "FY 12 months"])
def test_other_two_digit_numbers_are_not_years(text):
    assert catalog_route.question_years(text) == set()


def test_a_two_digit_fiscal_year_picks_its_report_without_an_assumption():
    t = decide_targets("Coca-Cola net income FY21", KO_YEARS, None, False)
    assert t.document_ids == ["ko21"] and "no year asked" not in t.understood
    assert sorted(decide_targets("Coca-Cola revenue FY21 vs FY22", KO_YEARS, None, False).document_ids) == ["ko21", "ko22"]


def test_a_quarter_with_a_two_digit_year_is_read():
    assert catalog_route.quarter_pairs("Intel revenue Q2 FY23") == [(2023, 2)]


# ---------------------------------------------------------------- light: a counted figure from 1900 to 2099 is not a year
@pytest.mark.parametrize("question", [
    "Công ty có hơn 2000 nhân viên không?", "Doanh thu có vượt 2050 triệu USD không?", "Lợi nhuận tăng từ 1950 triệu lên 2010 triệu đúng không?",
    "Does the company have more than 2000 employees?", "Did revenue exceed 2050 million?", "Did it grow to 2010 million?",
])
def test_a_counted_figure_is_not_a_year(question):
    assert catalog_route.question_years(question) == set()
    assert decide(question, [KO], 1).action == "proceed"


@pytest.mark.parametrize("question", [
    "In 2021 employees grew by how much?", "Năm 2021 nhân viên tăng bao nhiêu?", "Compare 2020 and 2021 employees", "Coca-Cola's 2021 stores and revenue",
    "Revenue in 2021 USD?", "Doanh thu 2021 (triệu USD)?",
])
def test_a_year_before_a_counted_noun_is_still_a_year(question):
    assert 2021 in catalog_route.question_years(question)


# ---------------------------------------------------------------- light: how the company defines an item is a question about its report
@pytest.mark.parametrize("question", ["Công ty định nghĩa free cash flow thế nào?", "Công ty tính ROIC như thế nào?", "How does the company define free cash flow?"])
def test_how_the_company_defines_an_item_is_searched(question):
    assert decide(question, [KO], 1).action == "proceed"


@pytest.mark.parametrize("question", ["Free cash flow là gì?", "Cách tính ROE là gì?", "What is free cash flow?"])
def test_a_textbook_definition_is_still_refused(question):
    assert decide(question, [KO], 1).action == "refuse_concept"
