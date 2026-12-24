"""The excerpts today's search sends for the several-report questions of the 350 (0 calls: stored query vectors and reranker scores only).
The official run of 13/12 searched once more with the question over all the reports together; the owner dropped that search on 23/12 (MULTIDOC_QUESTION_LANE_ALL).
  python build_excerpts.py <main folder>      writes excerpts_today.json {question id: {"chunks": [...], "docs": [reports searched]}}
Two checks before anything is written: with that search switched on again the excerpts are those of the official run (but for mdg_b15_012, where the
official run also searched Costco's 2019 report for a question on FY2015; the code no longer does), and with it off they are those the thesis
measured (versions/07_planner_matrix/results/v6_plan_full_13k.jsonl, 187 questions)."""
import json
import os
import sys
import tempfile
from pathlib import Path

HERE, DATA = Path(__file__).resolve().parent, Path(sys.argv[1]).resolve()
MATRIX = DATA / "versions" / "07_planner_matrix"
os.environ.pop("LAB_GPU_URL", None)  # a missing score must stop the script, not call a worker
sys.path.insert(0, str(MATRIX))
import matrix as X  # noqa: E402
import lab  # noqa: E402
old_scores, lab.QWEN = lab.QWEN, Path(tempfile.mkdtemp()) / "qwen.jsonl"
sys.path.insert(0, str(HERE.parents[2] / "backend"))
import app  # noqa: E402
assert str(HERE.parents[2]).lower() in str(list(app.__path__)[0]).lower(), app.__path__


def main():
    b = X.Bench()
    for p in (old_scores, *sorted(q for q in (MATRIX / "work").glob("qwen_store_*.jsonl") if "big" not in q.name)):
        b.scores._load_file(p)
    official = {r["id"]: r for r in map(json.loads, open(DATA / "versions/02_multi_doc/v4_winrank10_chandra/results/per_question.jsonl", encoding="utf-8"))}
    base, have = lab.base_plans(), {q["financebench_id"] for q in b.gold}
    extra = [q for q in lab.gold() if q["financebench_id"] not in have and official[q["financebench_id"]]["chunks"]]  # about a report the notebook lacks: no evidence to score
    b.plans.update({q["financebench_id"]: b._plan(q, b.parts.low(base[q["financebench_id"]])) for q in extra})
    b.gold += extra
    evaluate, both = b.store.evaluate_items, X.complete
    b.store.evaluate_items = lambda items, idx: evaluate(items, idx) if items else {"comp": True}
    X.complete = lambda evidence, chunks: both(evidence, chunks) if evidence else True
    run = lambda lane: {i: r["chunks"] for i, r in b.run(f"lane_{lane}", "plan", "QS", windows=True, keep=3, write=False, extra={"MULTIDOC_QUESTION_LANE_ALL": lane}).items()}  # noqa: E731
    before, today = run(True), run(False)
    thesis = X.load("v6_plan_full_13k")
    same = [i for i in before if before[i] == official[i]["chunks"]]
    print("with the dropped search:", len(same), "of", len(before), "as the official run; differ:", [i for i in before if i not in same])
    print("without it:", sum(today[i] == thesis[i]["chunks"] for i in thesis), "of", len(thesis), "as the thesis measured")
    print("today against the official run: other excerpts", sum(set(today[i]) != set(official[i]["chunks"]) for i in today), "| only another order",
          sum(set(today[i]) == set(official[i]["chunks"]) and today[i] != official[i]["chunks"] for i in today), "| of", len(today), "| pairs scored on a GPU", b.scores.scored_live)
    docs = {i: list(dict.fromkeys(d for p in b.plans[i] for d in (p["docs"] or b.parts.WS[i]))) for i in today}
    print("other reports searched than in the official run:", [i for i in docs if set(docs[i]) != set(official[i]["docs_searched"])])
    assert {i for i in before if i not in same} == {"mdg_b15_012"} and all(today[i] == thesis[i]["chunks"] for i in thesis)
    (HERE / "excerpts_today.json").write_text(json.dumps({i: {"chunks": today[i], "docs": docs[i]} for i in sorted(today)}, indent=0), encoding="utf-8", newline="\n")


main()
