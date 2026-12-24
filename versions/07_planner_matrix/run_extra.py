"""Second part, same rule, same store: sub-queries removed, evidence-loss stages of the cells shown in the thesis, notebooks of at most 5 reports, the planner wrong on purpose."""
import random
import matrix as X

b = X.Bench()
done = lambda t: (X.HERE / "results" / f"{t}.jsonl").exists()  # noqa: E731
cell = lambda tag, *a, **k: done(tag) or b.run(tag, *a, **k)  # noqa: E731
cell("plan_Qfull_13k", "plan", "Q", windows=True, keep=3)
cell("stage_pool_Q_vec_6", "pool", "Q", dense=1.0, rerank=False, budget=X.SIX)
cell("stage_pool_full_13k", "pool", "QS", windows=True, keep=3)
cell("stage_pool_full_6", "pool", "QS", windows=True, keep=3, budget=X.SIX)
cell("stage_plan_full_6", "plan", "QS", windows=True, keep=3, budget=X.SIX)
cell("stage_plan_full_13k", "plan", "QS", windows=True, keep=3)

# at most 5 reports per notebook (cap rule of 06_external/ws5_cap/run.py: needed reports, then the plan's, then a shuffle seeded with the question id)
raw, WS = b.lab.base_plans(), b.parts.WS
nd, small = b.lab.nd, {}
for q in b.gold:
    i, ws = q["financebench_id"], list(q["workspace"])
    if len(ws) > 5:
        norm = {nd(d): d for d in ws}
        keep = [norm[nd(d)] for d in q["required_docs"] if nd(d) in norm] + [norm[nd(d)] for p in raw[i] for d in (p["docs"] or []) if nd(d) in norm]
        keep = list(dict.fromkeys(keep))
        rest = [d for d in ws if d not in keep]
        random.Random(i).shuffle(rest)
        keep = (keep + rest)[:5]
        ws = [d for d in ws if d in keep]
    small[i] = [nd(d) for d in ws]
print("capped", sum(len(WS[i]) > 5 for i in small), "of", len(small), "mean size", sum(map(len, small.values())) / len(small))
b.parts.WS = small
cell("ws5_pool_Q_vec_6", "pool", "Q", dense=1.0, rerank=False, budget=X.SIX)
cell("ws5_pool_full_13k", "pool", "QS", windows=True, keep=3)
cell("ws5_plan_full_13k", "plan", "QS", windows=True, keep=3)
print("live pairs", b.scores.scored_live, "missing", len(b.scores.missing))
