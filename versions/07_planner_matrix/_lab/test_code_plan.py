from code_plan import clean, concepts, label_matches, queries, headings_plan, row_labels

T = "|---|---|\n"


def test_clean_drops_names_years_and_question_words():
    assert clean("How did CVS Health's operating margin change between FY2015 and FY2019?", [["cvs", "health"]]) == "operating margin"


def test_a_ratio_becomes_the_items_of_its_definition():
    q = concepts("What was the inventory turnover ratio?")
    assert any("cost of" in x and "income" in x for x in q) and any("inventories" in x and "balance sheet" in x for x in q)


def test_a_statement_item_gets_its_statement_and_usual_labels():
    assert concepts("total revenue in FY2015") == ["consolidated statements of income net sales total revenues"]
    assert concepts("which cities are the audit offices located in") == []


def test_an_input_of_two_ratios_is_asked_once():
    q = concepts("operating margin and net profit margin")
    assert len(q) == len(set(q)) and sum("net sales total revenues" in x for x in q) == 1


def test_row_labels_of_the_tables_found_in_the_question():
    chunk = {"chunk_type": "table", "text": "#### Members\n\n| | 2022 |\n" + T + "| Total paid members | 1 |\n| Total | 2 |\n| Household cards | 3 |"}
    labels = row_labels([chunk])
    assert "total paid member" in labels and "total" not in labels
    assert label_matches("how many total paid members did it have", labels) == ["total paid member"]


def test_the_longest_label_wins_and_a_covered_one_is_dropped():
    labels = {"operating lease", "operating lease liability", "lease liability"}
    assert label_matches("what were the operating lease liabilities", labels) == ["operating lease liability"]


def test_queries_put_definitions_first_are_unique_and_capped():
    q = queries("What were Nike's inventory turnover, quick ratio, return on assets and dividend payout ratio?", [["nike"]], set(), most=5)
    assert len(q) == 5 == len(set(q))


def test_a_question_in_words_is_searched_with_its_own_terms():
    assert queries("Which accounting firm audited Nike in FY2015, and in which city is the report signed?", [["nike"]], set()) == ["accounting firm audited", "city signed"]


def test_headings_of_the_best_excerpts_are_searched_everywhere_once():
    assert headings_plan(["Note 5. Inventories", "", "Note 5. Inventories", "Item 8."], ["a", "b"]) == [{"query": "inventories", "docs": ["a", "b"]}]


def test_months_and_the_short_company_name_are_dropped():
    assert clean("Does Costco have positive free float at June 30, 2021?", [["costco", "wholesale"]]) == "positive free float"


def test_fixed_asset_turnover_needs_only_its_two_inputs():
    assert len(concepts("fixed asset turnover")) == 2 and len(concepts("equity multiplier")) == 2


def test_an_item_of_a_segment_is_searched_with_the_segment_name():
    q = queries("What were the Pharmaceutical segment sales of Johnson & Johnson?", [["johnson", "johnson"]], set())
    assert "pharmaceutical segment sales" in q


def test_a_general_word_in_a_company_name_survives_elsewhere():
    assert clean("general ledger of General Mills", [["general", "mills"]]) == "general ledger"
