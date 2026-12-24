from plans import b1, b2, searched

WS = ["a15", "a16", "b15", "c15"]
P = [{"query": "income sales", "docs": ["a15", "c15"]}, {"query": "balance debt", "docs": ["a15"]}]


def test_b1_gives_a_missed_named_document_every_query_and_the_question():
    out = b1(P, ["a15", "b15"], "Q?", WS)
    assert out[:2] == P
    assert out[2:] == [{"query": "income sales", "docs": ["b15"]}, {"query": "balance debt", "docs": ["b15"]}, {"query": "Q?", "docs": ["b15"]}]


def test_b1_changes_nothing_when_no_named_document_is_missed():
    assert b1(P, ["a15"], "Q?", WS) == P
    assert b1(P, [], "Q?", WS) == P


def test_b2_searches_only_the_documents_the_code_chose():
    assert b2(P, ["a15", "b15"], WS) == [{"query": "income sales", "docs": ["a15", "b15"]}, {"query": "balance debt", "docs": ["a15", "b15"]}]


def test_b2_keeps_the_planner_when_the_question_names_nobody():
    assert b2(P, [], WS) == P


def test_an_item_without_documents_searches_the_whole_scope():
    assert searched([{"query": "x", "docs": []}], WS) == set(WS)


def test_an_empty_plan_stays_empty():
    assert b1([], ["a15"], "Q?", WS) == [] and b2([], ["a15"], WS) == []


def test_b3_gives_a_missed_document_the_queries_written_by_code():
    from plans import b3
    assert b3(P, ["b15"], "Q?", WS, ["q1", "q2"])[2:] == [{"query": x, "docs": ["b15"]} for x in ("q1", "q2", "Q?")]
    assert b3(P, ["a15"], "Q?", WS, ["q1"]) == P
