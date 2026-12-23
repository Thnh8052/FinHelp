"""G3: the documents a question targets, by @file or by code (no model), with defaults instead of blocking questions."""
from app.modules.query_router.target_resolver import Filing
from app.modules.query_router.target_scope import ScopeDoc, decide_targets


def doc(i, company, fy, ticker=None, form="10-K", end=None, covered=None):
    label = f"{company} | {form} | FY{fy}"
    card = {"entity": company, "aliases": [], "ticker": ticker}
    return ScopeDoc(i, label, card, Filing(i, company, form, fy, None, None, end or f"{fy}-12-28"), covered or [fy, fy - 1])


AMD24 = doc("amd24", "Advanced Micro Devices, Inc.", 2024, "AMD")
AMD25 = doc("amd25", "Advanced Micro Devices, Inc.", 2025, "AMD")
NV25 = doc("nv25", "NVIDIA Corporation", 2025, "NVDA", end="2025-01-26")
INTC25 = doc("intc25", "Intel Corporation", 2025, "INTC")
AAPL25 = doc("aapl25", "Apple Inc.", 2025, "AAPL", end="2025-09-27")
FIVE = [AMD24, AMD25, NV25, INTC25, AAPL25]


def test_clear_comparison_targets_one_file_per_company():
    t = decide_targets("Compare revenue of NVIDIA and AMD in fiscal 2025", FIVE, None, vi=False)
    assert sorted(t.document_ids) == ["amd25", "nv25"] and t.rule == "resolved"
    assert "NVIDIA Corporation | 10-K | FY2025" in t.understood and not t.alternatives


def test_no_year_lists_every_report_of_the_company_and_states_no_assumption():
    # 23/12: "Assumed: ... (no year asked: the latest period)" was false or needless in about half of the lines that carried it
    t = decide_targets("What was AMD's gross margin?", FIVE, None, vi=True)
    assert t.document_ids == ["amd25"] and t.alternatives == [{"document_id": "amd24", "label": AMD24.label, "document_ids": ["amd24"]}]
    assert t.understood == f"Tôi hiểu câu hỏi về: {AMD24.label}; {AMD25.label}." and not t.notes


def test_an_alternative_swaps_only_its_own_company_and_asking_with_it_keeps_the_others():
    # "total operating expenses of costco, pepsi and coca": the latest Costco is chosen, the older one is offered; asking with it must keep Pepsi and Coca-Cola
    costco15, costco19 = doc("c15", "Costco Wholesale Corporation", 2015, "COST"), doc("c19", "Costco Wholesale Corporation", 2019, "COST")
    pep17, ko19 = doc("p17", "PepsiCo, Inc.", 2017, "PEP"), doc("k19", "The Coca-Cola Company", 2019, "KO")
    docs = [ko19, pep17, costco15, costco19]
    question = "total operating expenses of costco, pepsi and coca-cola"
    t = decide_targets(question, docs, None, vi=False)
    assert sorted(t.document_ids) == ["c19", "k19", "p17"]
    (alt,) = t.alternatives
    assert alt["document_id"] == "c15" and sorted(alt["document_ids"]) == ["c15", "k19", "p17"]
    again = decide_targets(question, docs, alt["document_ids"], vi=False)
    assert sorted(again.document_ids) == ["c15", "k19", "p17"] and "do not cover" not in again.understood


def test_two_years_of_one_company_take_both_files():
    t = decide_targets("AMD revenue 2025 vs 2024", FIVE, None, vi=False)
    assert sorted(t.document_ids) == ["amd24", "amd25"]


def test_lower_case_and_ticker_match():
    assert decide_targets("doanh thu amd năm 2025", FIVE, None, vi=True).document_ids == ["amd25"]
    assert decide_targets("nvda revenue fy2025", FIVE, None, vi=False).document_ids == ["nv25"]


def test_duplicate_reports_take_the_latest_period_and_list_the_other():
    dup = doc("amd25b", "Advanced Micro Devices, Inc.", 2025, "AMD", end="2026-01-02")
    t = decide_targets("AMD revenue fiscal 2025", [AMD25, dup, NV25], None, vi=False)
    assert t.document_ids == ["amd25b"] and t.alternatives[0]["document_id"] == "amd25"


def test_a_year_only_in_a_later_report_uses_its_comparative_column():
    t = decide_targets("AMD revenue in fiscal 2023", [AMD24, NV25], None, vi=False)
    assert t.document_ids == ["amd24"] and t.from_later and t.understood == f"I understood the question as about: {AMD24.label}."


def test_no_company_named_leaves_the_choice_to_the_planner():
    t = decide_targets("Which company had the highest revenue?", FIVE, None, vi=False)
    assert t.document_ids == [] and t.rule == "none" and not t.understood


def test_mentions_win_and_a_conflicting_name_is_answered_not_blocked():
    t = decide_targets("doanh thu NVIDIA năm 2025", FIVE, ["amd25"], vi=True)
    assert t.document_ids == ["amd25"] and t.rule == "mentions"
    assert "NVIDIA" in t.understood and "không có trong file được tag" in t.understood
    assert any("does not cover" in n or "do not cover" in n for n in t.notes) and any("tag the right file" in n for n in t.notes)


def test_mentions_flag_a_year_the_tagged_file_does_not_cover():
    t = decide_targets("revenue in 2019", FIVE, ["amd25"], vi=False)
    assert t.document_ids == ["amd25"] and "FY2019" in t.understood


def test_two_mentions_target_both_without_notes_of_conflict():
    t = decide_targets("compare revenue", FIVE, ["amd25", "nv25"], vi=False)
    assert t.document_ids == ["amd25", "nv25"] and not any("tag the right file" in n for n in t.notes)


def test_a_year_earlier_adds_the_previous_report():
    assert sorted(decide_targets("How much more cash did AMD have at the end of 2025 than a year earlier?", FIVE, None, vi=False).document_ids) == ["amd24", "amd25"]


def test_several_quarter_year_pairs_in_one_question():
    q1 = doc("intc23q1", "Intel Corporation", 2023, "INTC", form="earnings release")
    q1.filing.fiscal_quarter = 1
    s3 = doc("crm23q3", "Salesforce, Inc.", 2023, "CRM", form="10-Q")
    s3.filing.fiscal_quarter = 3
    s2 = doc("crm24q2", "Salesforce, Inc.", 2024, "CRM", form="earnings release")
    s2.filing.fiscal_quarter = 2
    t = decide_targets("Rank Salesforce's fiscal third quarter of 2023, Salesforce's fiscal second quarter of 2024 and Intel's first quarter of 2023",
                       [q1, s3, s2], None, vi=False)
    assert sorted(t.document_ids) == ["crm23q3", "crm24q2", "intc23q1"]


def test_a_named_report_type_is_preferred():
    k8 = doc("mcd8k", "McDonald's Corporation", 2023, form="8-K")
    er = doc("mcder", "McDonald's Corporation", 2023, form="earnings release")
    assert decide_targets("In McDonald's 8-K of August 14, 2023, what was the coupon?", [er, k8], None, vi=False).document_ids == ["mcd8k"]


def test_a_name_no_catalog_carries_does_not_stop_the_named_company_being_targeted():
    rbc = doc("rbc", "Royal Bank of Canada", 2025)
    td = doc("td", "The Toronto-Dominion Bank", 2025)
    t = decide_targets("What was RBC's net margin according to TD in fiscal 2025?", [rbc, td], None, vi=False)
    assert t.document_ids == ["rbc"]  # "TD" is no catalog name (no ticker confirmed): only RBC is forced


def test_a_second_name_no_catalog_carries_leaves_the_choice_to_the_planner():
    rbc = doc("rbc", "Royal Bank of Canada", 2025)
    td = doc("td", "The Toronto-Dominion Bank", 2025)
    t = decide_targets("What was the net margin of RBC and of TD in fiscal 2025?", [rbc, td], None, vi=False)
    assert t.document_ids == [] and t.rule == "none"  # forcing RBC would hide the TD report from the planner


def test_quarter_pairs_of_another_company_invent_no_comparative_assumption():
    q1 = doc("intc", "Intel Corporation", 2023, form="earnings release")
    q1.filing.fiscal_quarter = 1
    s2 = doc("crm", "Salesforce, Inc.", 2024, form="earnings release", covered=[2024, 2023])
    s2.filing.fiscal_quarter = 2
    t = decide_targets("Compare the revenue of Intel in Q1 2023 and Salesforce in Q2 fiscal 2024.", [q1, s2], None, vi=False)
    assert sorted(t.document_ids) == ["crm", "intc"] and "comparative" not in t.understood



# ---------------------------------------------------------------- each company keeps its own year when the clauses are joined by with / or / với / và (demo check 10/12)
NKE21 = doc("nke21", "NIKE, Inc.", 2021, "NKE", end="2021-05-31", covered=[2021, 2020, 2019])
KO22 = doc("ko22", "The Coca-Cola Company", 2022, "KO", covered=[2022, 2021, 2020])


def _own_years(question, vi):
    t = decide_targets(question, [NKE21, KO22], None, vi=vi)
    assert sorted(t.document_ids) == ["ko22", "nke21"], question
    assert "comparative column" not in t.understood and "cột so sánh" not in t.understood, (question, t.understood)


def test_english_clauses_joined_by_with_or_keep_their_own_year():
    _own_years("Compare Nike's net income in FY2021 with Coca-Cola's net income in FY2022. Which was higher?", vi=False)
    _own_years("Which was more profitable, Nike in FY2021 or Coca-Cola in FY2022?", vi=False)


def test_vietnamese_clauses_keep_their_own_year():
    _own_years("So sánh lợi nhuận của Nike năm 2021 với Coca-Cola năm 2022", vi=True)
    _own_years("Lợi nhuận của Nike năm 2021 và Coca-Cola năm 2022", vi=True)
    _own_years("Lợi nhuận của Nike năm 2021 so với Coca-Cola năm 2022 thế nào?", vi=True)
    _own_years("Nike năm 2021 lãi bao nhiêu, còn Coca-Cola năm 2022?", vi=True)
    _own_years("Nike năm 2021 hay Coca-Cola năm 2022 lãi nhiều hơn?", vi=True)


def test_one_year_shared_by_both_companies_still_applies_to_both():
    # "in FY2017: Coca-Cola or PepsiCo": the year is asked of both (gold v2 mdg_b17_001); Coca-Cola's FY2017 comes from its FY2019 report
    ko19, pep17 = doc("ko19", "The Coca-Cola Company", 2019, "KO", covered=[2019, 2018, 2017]), doc("pep17", "PepsiCo, Inc.", 2017, "PEP")
    pep19 = doc("pep19", "PepsiCo, Inc.", 2019, "PEP", covered=[2019, 2018, 2017])  # losing the year would take PepsiCo's latest report
    for q, vi in (("Which company had a higher gross margin in FY2017: Coca-Cola or PepsiCo?", False),
                  ("What was the FY2017 effective tax rate of Coca-Cola and PepsiCo?", False),  # took PepsiCo FY2019 before 11/12
                  ("Năm 2017, biên lợi nhuận gộp của Coca-Cola hay PepsiCo cao hơn?", True)):
        t = decide_targets(q, [ko19, pep17, pep19], None, vi=vi)
        assert sorted(t.document_ids) == ["ko19", "pep17"], q
        assert t.from_later and "comparative column" not in t.understood and "cột so sánh" not in t.understood, (q, t.understood)


# ---------------------------------------------------------------- 23/12: the notes and the shown line never narrow a question to part of its reports
COST15, COST19 = doc("cost15", "Costco Wholesale Corporation", 2015, "COST"), doc("cost19", "Costco Wholesale Corporation", 2019, "COST")
WMT15 = doc("wmt15", "WAL-MART STORES, INC.", 2015, "WMT")


def test_a_question_about_every_filing_is_not_said_to_be_about_the_latest_one():
    # gold v2: the answer ranked two of the three filings because a note named only the latest Costco report
    WMT15.card["aliases"] = ["Walmart"]
    for q, vi in (("Across the Costco and Walmart filings in the workspace, rank each filing by net sales from highest to lowest.", False),
                  ("Xếp hạng từng báo cáo của Costco và Walmart theo doanh thu thuần từ cao xuống thấp.", True)):
        t = decide_targets(q, [COST15, COST19, WMT15], None, vi=vi)
        assert all(d.label in t.understood for d in (COST15, COST19, WMT15)), t.understood
        assert not t.notes and "Assumed" not in t.understood and "Giả định" not in t.understood


def test_a_named_company_whose_year_matches_no_report_is_still_in_the_shown_line():
    # gold v2: "expected for 2020" is in Lockheed's FY2019 report; a note without Lockheed made the answer say that it had no such report
    lmt19 = doc("lmt19", "Lockheed Martin Corporation", 2019, "LMT")
    for q, vi in (("What revenue did AMD report in FY2025, and what pension benefit did Lockheed Martin expect for 2020?", False),
                  ("Doanh thu của AMD năm 2025 là bao nhiêu, và Lockheed Martin dự kiến lợi ích lương hưu bao nhiêu cho năm 2020?", True)):
        t = decide_targets(q, [AMD25, lmt19], None, vi=vi)
        assert t.document_ids == ["amd25"] and lmt19.label in t.understood and not t.notes, t.understood


def test_a_report_selected_twice_is_named_once_in_the_shown_line():
    dup = doc("amd25b", "Advanced Micro Devices, Inc.", 2025, "AMD", end="2026-01-02")
    t = decide_targets("AMD revenue fiscal 2025", [AMD25, dup, NV25], None, vi=False)
    assert t.document_ids == ["amd25b"] and t.understood == f"I understood the question as about: {AMD25.label}."
