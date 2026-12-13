"""Tests for t2_sample.pick: the fixed T2-RAGBench sample (phase B of final_eval.md)."""
from t2_sample import pick


def rows(n_ctx=50, per_ctx=3, bad=()):
    out = []
    for c in range(n_ctx):
        for k in range(per_ctx):
            i = f"q{c}_{k}"
            out.append({"id": i, "context_id": f"ctx{c}", "program_answer": "x" if i in bad else str(c + k / 10)})
    return out


def test_same_seed_same_sample_and_size():
    a, b = pick(rows(), 20, 7), pick(rows(), 20, 7)
    assert a == b and len(a) == 20


def test_other_seed_other_sample():
    assert pick(rows(), 20, 7) != pick(rows(), 20, 8)


def test_one_question_per_context():
    r = {x["id"]: x["context_id"] for x in rows()}
    ids = pick(rows(), 40, 1)
    assert len({r[i] for i in ids}) == 40


def test_non_numeric_answers_never_picked():
    bad = {f"q{c}_{k}" for c in range(50) for k in range(3) if c % 2 == 0}
    ids = pick(rows(bad=bad), 25, 3)
    assert not set(ids) & bad and len(ids) == 25


def test_too_few_contexts_raises():
    try:
        pick(rows(n_ctx=5), 6, 1)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


# --- pick_reports: B-ladder sample grouped by report ---
from t2_sample import pick_reports


def report_rows(n_rep=30, pages=6, per_page=3, bad=()):
    """n_rep reports (company r<k>, year 2019), each with `pages` pages of `per_page` questions."""
    out = []
    for r in range(n_rep):
        for p in range(pages):
            for k in range(per_page):
                i = f"r{r}_p{p}_q{k}"
                out.append({"id": i, "context_id": f"r{r}_p{p}", "company_name": f"r{r}", "report_year": "2019",
                            "program_answer": "x" if i in bad else "1.5"})
    return out


def _rep(i):
    return i.split("_")[0]


def _page(i):
    return "_".join(i.split("_")[:2])


def test_reports_deterministic_and_limits():
    a = pick_reports(report_rows(), n_reports=15, per_report=10, per_page=2, seed=5)
    assert a == pick_reports(report_rows(), n_reports=15, per_report=10, per_page=2, seed=5)
    reps = {}
    for i in a:
        reps.setdefault(_rep(i), []).append(i)
    assert len(reps) == 15 and all(len(v) == 10 for v in reps.values())
    pages = {}
    for i in a:
        pages[_page(i)] = pages.get(_page(i), 0) + 1
    assert max(pages.values()) <= 2


def test_reports_other_seed_other_reports():
    a = {_rep(i) for i in pick_reports(report_rows(), 15, 10, 2, seed=5)}
    b = {_rep(i) for i in pick_reports(report_rows(), 15, 10, 2, seed=6)}
    assert a != b


def test_reports_skip_small_reports_and_non_numeric():
    rows = report_rows(n_rep=20)
    # report r0 keeps only 3 numeric questions -> below min_q, never chosen
    bad = {x["id"] for x in rows if x["company_name"] == "r0" and not x["id"].endswith("p0_q0") and not x["id"].endswith("p1_q0") and not x["id"].endswith("p2_q0")}
    rows = report_rows(n_rep=20, bad=bad)
    ids = pick_reports(rows, n_reports=19, per_report=10, per_page=2, seed=1, min_q=8)
    assert "r0" not in {_rep(i) for i in ids} and not set(ids) & bad


def test_reports_too_few_raises():
    try:
        pick_reports(report_rows(n_rep=5), n_reports=6, per_report=10, per_page=2, seed=1)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


# --- drop_reports: reports removed after sampling (image-heavy / not downloadable), others unchanged ---
from t2_sample import drop_reports


def test_drop_reports_removes_only_named_reports_and_keeps_order():
    rows = [{"id": "a", "company_name": "X"}, {"id": "b", "company_name": "Y"}, {"id": "c", "company_name": "X"}]
    assert drop_reports(rows, ["c", "b", "a"], {"X"}) == ["b"]
