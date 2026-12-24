"""The several-report cells again with the retrieval of branch feat/answer-behavior: the search with the question over all the chosen reports together is off (owner 23/12/2026).
python run_v6.py main | parts | curve | extra        (stored reranker scores; LAB_GPU_URL only if a pair is missing; no paid call)

RULE, written before the runs (24/12/2026)
- Nothing is chosen from these numbers. The lane was dropped on 23/12 because 511 of the 532 excerpts it kept were already found by another search; the thesis must describe the system that runs.
- First check: v6_plan_full_13k must give the excerpts of results/abl_qlane.jsonl (old code, lane emptied) on 187/187 questions, and the reports named by code must be those of the old code.
  AMENDED after the first try (it stopped at 185/187): the lane also gave its question extra window scores, which changed the order of excerpts in 2 questions (mdg_b06_011, mdg_b17_009);
  question_lane/count_pairs.json of 23/12, where the lane is not sent at all, had the same 185. The check is now: 185/187 identical and the same completeness on 187/187.
- MAIN comparison, unchanged: final configuration against shared search with the same techniques, 13,000 tokens, 187 questions. All other comparisons are descriptive.
- Every cell is reported whatever the direction. A part is called useful only if the 95 % interval excludes 0. Rows without windows (ladder steps 1 to 4) never had the lane: not run again."""
import json
import sys
from pathlib import Path
import matrix as X

ROOT = X.HERE.parents[1]
NEW = ROOT / ".claude" / "worktrees" / "answer-behavior" / "backend"
import lab  # noqa: E402
WHAT = sys.argv[1]
OLD, WORK = lab.QWEN, X.HERE / "work"
lab.QWEN = WORK / f"qwen_store_v6_{WHAT}.jsonl"
sys.path.insert(0, str(NEW))
import app  # noqa: E402
assert str(NEW).lower() in str(list(app.__path__)[0]).lower(), app.__path__
b = X.Bench()
from app.core.config import settings  # noqa: E402
assert settings.MULTIDOC_QUESTION_LANE_ALL is False
for p in (OLD, *sorted(q for q in WORK.glob("qwen_store_*.jsonl") if "big" not in q.name)):
    b.scores._load_file(p)
P, low, F = b.parts, b.parts.low, dict(windows=True, keep=3)
cap = lambda t: {**X.CAP, "MULTIDOC_PLANNED_MAX_TOKENS": t}  # noqa: E731
run = lambda tag, *a, **k: b.run("v6_" + tag, *a, **{**F, **k})  # noqa: E731

if WHAT == "main":
    (WORK / "named_new.json").write_text(json.dumps(P.NAMED), encoding="utf-8")
    now, ref = run("plan_full_13k", "plan", "QS"), X.load("abl_qlane")
    same = sum(now[i]["chunks"] == ref[i]["chunks"] for i in ref)
    print("same excerpts as the old code with the lane emptied:", same, "/", len(ref), flush=True)
    assert same == 185 and all(now[i]["comp"] == ref[i]["comp"] for i in ref)
    run("pool_full_13k", "pool", "QS")
    run("plan_full_6", "plan", "QS", budget=X.SIX)
    run("pool_full_6", "pool", "QS", budget=X.SIX)
    run("each_full_13k", "each", "QS")
    code = {i: [{"query": s, "docs": P.NAMED[i] or P.WS[i]} for s in dict.fromkeys(p["query"] for p in b.plans[i] if p["query"] != q["question"])] for q in b.gold for i in [q["financebench_id"]]}
    run("code_full_13k", "plan", "QS", plans=code)
elif WHAT == "parts":
    run("abl_rerank", "plan", "QS", rerank=False)
    run("abl_budget", "plan", "QS", budget=cap(8192))
    run("abl_bm25", "plan", "QS", dense=1.0)
    run("abl_doclane", "plan", "S")
    run("abl_windows", "plan", "QS", windows=False)
    run("abl_rel", "plan", "QS", rel=0.5)
    run("abl_r5", "plan", "QS", plans={i: low(p) for i, p in lab.base_plans().items()})
    run("abl_subq_same_tokens", "plan", "Q", rel=0.0)
    run("plan_Qfull_13k", "plan", "Q")
elif WHAT == "curve":
    for t in (4000, 6000, 10000, 16000, 20000):
        for arm in ("pool", "plan"):
            run(f"curve_{arm}_{t}", arm, "QS", budget=cap(t))
    run("curve_pool_8192", "pool", "QS", budget=cap(8192))
elif WHAT == "extra":
    HS, original = b.HS, b.HS.allocate_planned

    def by_score(lanes, tokens, max_chunks, max_tokens):
        best = {}
        for r, sc in lanes:
            for c in HS._near_best(r, sc):
                best[c] = max(best.get(c, -1.0), sc.get(c, 0.0))
        out, used = [], 0
        for c in sorted(best, key=lambda c: -best[c])[:max_chunks]:
            if out and used + tokens.get(c, 0) > max_tokens:
                break
            out.append(c)
            used += tokens.get(c, 0)
        return out
    HS.allocate_planned = by_score
    for n, c in (("13k", X.CAP), ("8192", cap(8192)), ("6", X.SIX)):
        run(f"by_score_{n}", "plan", "QS", budget=c)
    HS.allocate_planned = original
    spread = {}
    for q in b.gold:
        i = q["financebench_id"]
        docs = list(dict.fromkeys(d for p in b.plans[i] for d in (p["docs"] or P.WS[i])))
        spread[i] = [{"query": s, "docs": docs} for s in dict.fromkeys(p["query"] for p in b.plans[i]) if s != q["question"]]
    for n, c in (("13k", X.CAP), ("8192", cap(8192)), ("6", X.SIX)):
        run(f"spread_{n}", "plan", "QS", budget=c, plans=spread)
    gold = b.gold
    for name in ("k3_u0", "k3_u1", "k3_u2", "k3_u3", "k4", "k5"):  # plans made wrong on purpose: one needed report left out (k3), one swapped (k4), all swapped (k5)
        bad = P.SETS[name]
        b.gold = [q for q in gold if bad.get(q["financebench_id"])]
        run(f"wrong_{name}", "plan", "QS", plans={q["financebench_id"]: b._plan(q, low(bad[q["financebench_id"]])) for q in b.gold})
print("pairs scored on the GPU:", b.scores.scored_live, flush=True)
