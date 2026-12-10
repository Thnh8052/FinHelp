from review_tables import missing_evidence, proportion_ci


def test_proportion_ci_contains_the_rate():
    pct, lo, hi, wlo, whi = proportion_ci([1] * 49 + [0] * 9)
    assert pct == 84.48
    assert lo < pct < hi and wlo < pct < whi


def test_missing_evidence_lists_pages_without_a_chosen_evidence_chunk():
    row = {"docs": [
        {"doc": "a", "required": True, "evidence_pages": [5, 9], "chunks": [
            {"pages": [5], "evidence": True, "status": "chosen"},
            {"pages": [9], "evidence": True, "status": "cut_rel"},
        ]},
        {"doc": "b", "required": True, "evidence_pages": [3], "chunks": []},
        {"doc": "c", "required": False, "evidence_pages": [1], "chunks": []},
    ]}
    assert missing_evidence(row) == [("a", 9, "cut_rel"), ("b", 3, "not_in_candidates")]
