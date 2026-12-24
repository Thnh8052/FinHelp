"""Every cell of RULE.md on MultiDoc-200: python run_multi.py (finished cells are kept)"""
import matrix as X

b = X.Bench()
done = lambda t: (X.HERE / "results" / f"{t}.jsonl").exists()  # noqa: E731


def cell(tag, *a, **k):
    if not done(tag):
        b.run(tag, *a, **k)


for size, budget in (("6", X.SIX), ("13k", X.CAP)):
    for arm in ("pool", "plan"):
        for rr in (False, True):
            for w, wn in ((1.0, "vec"), (0.7, "hyb")):
                for qs in ("Q", "QS"):
                    cell(f"{arm}_{qs}_{wn}{'_rr' if rr else ''}_{size}", arm, qs, dense=w, rerank=rr, budget=budget)
        cell(f"{arm}_full_{size}", arm, "QS", windows=True, keep=3, budget=budget)
# stronger variants of shared search: no 20 % threshold; the plan arm's own depth per search; the question alone with everything on
cell("pool_full_norel_13k", "pool", "QS", windows=True, keep=3, rel=0.0)
cell("pool_full_depth15_13k", "pool", "QS", windows=True, keep=3, same_depth=False)
cell("pool_Qfull_13k", "pool", "Q", windows=True, keep=3)
cell("pool_Qfull_norel_13k", "pool", "Q", windows=True, keep=3, rel=0.0)
# reports chosen by code (company name and year), the planner's sub-queries
P = b.parts
code = {}
for q in b.gold:
    i = q["financebench_id"]
    docs = P.NAMED[i] or P.WS[i]
    code[i] = [{"query": s, "docs": docs} for s in dict.fromkeys(p["query"] for p in b.plans[i] if p["query"] != q["question"])]
cell("code_full_13k", "plan", "QS", windows=True, keep=3, plans=code)
# the whole store of 50 reports
ALL = sorted(b.by_doc)
for size, budget in (("6", X.SIX), ("13k", X.CAP)):
    for rr in (False, True):
        for qs in ("Q", "QS"):
            cell(f"corpus_{qs}_vec{'_rr' if rr else ''}_{size}", "pool", qs, dense=1.0, rerank=rr, budget=budget, scope=ALL)
# every report of the notebook searched alone, none chosen
cell("each_full_13k", "each", "QS", windows=True, keep=3)
cell("each_full_6", "each", "QS", windows=True, keep=3, budget=X.SIX)
print("live pairs", b.scores.scored_live, "missing", len(b.scores.missing))
