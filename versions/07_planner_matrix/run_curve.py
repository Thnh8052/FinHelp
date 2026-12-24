"""Evidence completeness against the token budget, with and without the planner (full techniques, cached scores). Descriptive: the budget of the system stays 13,000."""
import matrix as X
b = X.Bench()
for t in (4000, 6000, 8192, 10000, 13000, 16000, 20000):
    for arm in ("pool", "plan"):
        b.run(f"curve_{arm}_{t}", arm, "QS", windows=True, keep=3, budget={**X.CAP, "MULTIDOC_PLANNED_MAX_TOKENS": t})
print("live", b.scores.scored_live)
