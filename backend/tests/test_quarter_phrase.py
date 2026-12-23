"""A quarter written in Vietnamese ("quý 2 năm 2023") is read as that quarter, like "Q2 2023".
Production check 20/11: it was read as a whole year, no annual report exists, and the line above the answer wrongly said the year came from a
comparative column of a later report."""
import pytest

from app.modules.query_router import catalog_route
from app.modules.query_router.target_resolver import Filing
from app.modules.query_router.target_scope import ScopeDoc, decide_targets


def release(i, company, ticker, fy, quarter, end):
    card = {"entity": company, "aliases": [], "ticker": ticker}
    return ScopeDoc(i, f"{company} | earnings release | FY{fy} Q{quarter}", card, Filing(i, company, "earnings release", fy, quarter, None, end), [fy, fy - 1])


MCD = release("mcd", "McDonald's Corporation", "MCD", 2023, 2, "2023-06-30")
INTC = release("intc", "Intel Corporation", "INTC", 2023, 1, "2023-04-01")
CRM = release("crm", "Salesforce, Inc.", "CRM", 2024, 2, "2023-07-31")
DOCS = [MCD, INTC, CRM]

SAME_QUARTER = [  # every way of writing "the second quarter of 2023" that a user types, in English and in Vietnamese
    "Q2 2023", "q2 fy2023", "second quarter of 2023", "the second quarter of fiscal year 2023",
    "quý 2 năm 2023", "Quý 2/2023", "quý 2-2023", "quý II năm 2023", "quý hai năm 2023", "quý 2 của năm 2023",
    "quý 2 năm tài chính 2023", "quý 2 FY2023", "Q2 năm 2023", "quy 2 nam 2023",
]


@pytest.mark.parametrize("phrase", SAME_QUARTER)
def test_every_way_of_writing_a_quarter_gives_the_same_pair(phrase):
    assert catalog_route.quarter_pairs(f"What was the revenue in {phrase}?") == [(2023, 2)]


def test_several_quarters_in_one_vietnamese_question_keep_their_own_years():
    assert catalog_route.quarter_pairs("so sánh quý 1 năm 2023 và quý 4 năm tài chính 2024") == [(2023, 1), (2024, 4)]


@pytest.mark.parametrize("text", ["doanh thu năm 2023", "quý 5 năm 2023", "quý này", "quý 2 năm ngoái", "quý 2 và năm 2023 là hai kỳ khác nhau"])
def test_no_quarter_is_invented(text):
    assert catalog_route.quarter_pairs(text) == []


@pytest.mark.parametrize("vi,question", [
    (True, "Doanh thu và thu nhập hoạt động của McDonald's quý 2 năm 2023 là bao nhiêu?"),
    (True, "Doanh thu McDonald's quý II/2023 là bao nhiêu?"),
    (False, "What were McDonald's revenue and operating income in Q2 2023?"),
])
def test_a_quarter_with_its_own_report_is_not_said_to_come_from_a_comparative_column(vi, question):
    t = decide_targets(question, DOCS, None, vi=vi)
    assert t.document_ids == ["mcd"] and t.rule == "resolved" and not t.from_later
    assert "cột so sánh" not in t.understood and "comparative" not in t.understood
    assert "Giả định" not in t.understood and "Assumed" not in t.understood


def test_two_companies_in_vietnamese_each_get_their_own_quarter_and_no_false_assumption():
    t = decide_targets("So sánh tổng doanh thu của Intel quý 1 năm 2023 và Salesforce quý 2 năm tài chính 2024.", DOCS, None, vi=True)
    assert sorted(t.document_ids) == ["crm", "intc"] and not t.from_later
    assert "cột so sánh" not in t.understood and "Giả định" not in t.understood


def test_a_vietnamese_quarter_no_report_covers_still_falls_back_to_the_year_rule():
    # the quarter is parsed (no longer a whole year), and McDonald's has no Q3 2023 report: no document is forced, nothing is said to be a comparative column
    t = decide_targets("Doanh thu McDonald's quý 3 năm 2023 là bao nhiêu?", DOCS, None, vi=True)
    assert "cột so sánh" not in t.understood


# R3 (23/12/2026): other ways to write the same quarter. They were not read as a quarter, so another quarter's report was searched.
@pytest.mark.parametrize("phrase", [
    "2nd quarter of 2023", "the 2nd fiscal quarter of 2023", "2Q 2023", "2Q23", "2Q'23", "Q2'23", "Q2FY23", "second-quarter 2023", "quí 2 năm 2023", "quí II/2023",
    "quý thứ hai năm 2023", "quý thứ 2 năm 2023", "quy thu hai nam 2023",
])
def test_other_ways_of_writing_a_quarter_give_the_same_pair(phrase):
    assert catalog_route.quarter_pairs(f"What was the revenue in {phrase}?") == [(2023, 2)]


@pytest.mark.parametrize("text", ["Q2 23% growth", "12Q23 model", "quý vị năm 2023", "the 2nd largest segment in 2023", "year ended June 30, 2023", "in 2Q 23% of sales"])
def test_these_name_no_quarter_and_year(text):
    assert catalog_route.quarter_pairs(text) == []


def ten_q(i, company, ticker, fy, quarter, end):
    card = {"entity": company, "aliases": [], "ticker": ticker}
    return ScopeDoc(i, f"{company} 10-Q FY{fy} Q{quarter}", card, Filing(i, company, "10-Q", fy, quarter, None, end), [fy, fy - 1])


AMZN = [ten_q("a1", "Amazon.com, Inc.", "AMZN", 2023, 1, "2023-03-31"), ten_q("a2", "Amazon.com, Inc.", "AMZN", 2023, 2, "2023-06-30"),
        ten_q("a3", "Amazon.com, Inc.", "AMZN", 2023, 3, "2023-09-30")]
NKE = [ten_q("n1", "NIKE, Inc.", "NKE", 2024, 1, "2023-08-31"), ten_q("n2", "NIKE, Inc.", "NKE", 2024, 2, "2023-11-30")]


@pytest.mark.parametrize("question,want", [
    ("Amazon revenue for the quarter ended June 30, 2023?", ["a2"]),
    ("Amazon revenue in the three months ended June 30, 2023?", ["a2"]),
    ("Amazon revenue in the three months ended 30 June 2023?", ["a2"]),
    ("Amazon revenue in the quarter ended September 2023?", ["a3"]),
    ("Doanh thu của Amazon trong ba tháng kết thúc ngày 30/6/2023?", ["a2"]),
    ("Doanh thu của Amazon quý kết thúc ngày 30 tháng 6 năm 2023?", ["a2"]),
    ("NIKE revenue in the quarter ended November 30, 2023?", ["n2"]),  # its fiscal Q2 of 2024: the date decides, not the calendar
    ("Amazon operating cash flow in the six months ended June 30, 2023?", ["a2"]),  # the year-to-date column is in that quarter's report
    ("Doanh thu của Amazon 6 tháng đầu năm 2023?", ["a2"]),
    ("Doanh thu của Amazon nửa đầu năm 2023?", ["a2"]),
    ("Doanh thu của Amazon 9 tháng đầu năm 2023?", ["a3"]),
    ("Amazon revenue in the first half of 2023?", ["a2"]),
    ("Amazon revenue in the first nine months of 2023?", ["a3"]),
    ("Amazon revenue in H1 2023?", ["a2"]),
    ("Amazon revenue in 1H23?", ["a2"]),
])
def test_a_period_end_or_the_first_months_choose_the_report_that_prints_them(question, want):
    assert decide_targets(question, AMZN + NKE, None, vi=False).document_ids == want


def test_the_first_half_is_never_called_the_second_quarter():
    """The report is the second quarter's, the figure is the six-month column: no rule may turn the words into "Q2"."""
    question = "Doanh thu của Amazon 6 tháng đầu năm 2023?"
    assert catalog_route.quarter_pairs(question) == [] and catalog_route.quarters_named(question) == []
    assert "Q2 2023" not in catalog_route.full_periods(question)


def test_a_period_end_no_report_has_changes_nothing():
    asked, plain = "Amazon revenue in the quarter ended December 31, 2023?", "Amazon revenue in 2023?"
    assert decide_targets(asked, AMZN, None, vi=False).document_ids == decide_targets(plain, AMZN, None, vi=False).document_ids
