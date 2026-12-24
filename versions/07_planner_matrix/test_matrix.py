"""Tests of the matrix harness: lanes of each arm, the per-question rerank depth, and the second scorer."""
import matrix as X


def _plan():
    return [{"query": "revenue", "docs": ["a"]}, {"query": "inventory", "docs": ["a", "b"]}]


def test_pool_arm_searches_each_query_once_over_every_report():
    lanes = X.lanes("pool", "QS", "q?", _plan(), ["a", "b", "c"])
    assert lanes == [("revenue", ["a", "b", "c"]), ("inventory", ["a", "b", "c"]), ("q?", ["a", "b", "c"])]
    assert X.lanes("pool", "Q", "q?", _plan(), ["a", "b", "c"]) == [("q?", ["a", "b", "c"])]


def test_plan_arm_searches_each_chosen_report_alone():
    assert X.lanes("plan", "QS", "q?", _plan(), ["a", "b", "c"]) == [("revenue", ["a"]), ("inventory", ["a"]), ("inventory", ["b"]), ("q?", ["a"]), ("q?", ["b"])]
    assert X.lanes("plan", "Q", "q?", _plan(), ["a", "b", "c"]) == [("q?", ["a"]), ("q?", ["b"])]


def test_each_arm_searches_every_report_alone():
    assert len(X.lanes("each", "QS", "q?", _plan(), ["a", "b", "c"])) == 9


def test_pool_reranks_as_many_candidates_as_the_plan_arm():
    assert X.depth(15, n_plan=5, n_arm=3) == 25
    assert X.depth(15, n_plan=5, n_arm=5) == 15
    assert X.depth(15, n_plan=1, n_arm=3) == 15  # never fewer than the plan arm's own depth


def test_second_scorer_follows_appendix_b():
    ev = [{"doc_name": "A_2020", "evidence_page_num": 4, "evidence_text": "Net sales were $280,522 million during fiscal twenty nineteen overall period", "is_primary": True}]
    good = {"doc_id": "a_2020", "page_tok": {"5": 10}, "text": "sales were $280,522 million during fiscal twenty"}
    assert X.complete(ev, [good])
    assert not X.complete(ev, [{**good, "page_tok": {"6": 10}}])
    assert not X.complete(ev, [{**good, "doc_id": "b_2020"}])
    assert not X.complete(ev, [{**good, "text": "nothing here"}])
    assert X.complete([{**ev[0], "evidence_text": "Net sales"}], [{**good, "text": "nothing here"}])  # fewer than 6 distinctive words: the page is enough
