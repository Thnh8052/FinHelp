"""One factor removed from the final configuration (all settings as in 02_multi_doc/steps, x_*), on today's main and with this harness."""
import matrix as X
b = X.Bench()
F = dict(windows=True, keep=3)
cell = lambda t, *a, **k: (X.HERE / "results" / f"{t}.jsonl").exists() or b.run(t, *a, **k)  # noqa: E731
cell("abl_rerank", "plan", "QS", rerank=False, **F)
cell("abl_budget", "plan", "QS", budget={**X.CAP, "MULTIDOC_PLANNED_MAX_TOKENS": 8192}, **F)
cell("abl_bm25", "plan", "QS", dense=1.0, **F)
cell("abl_doclane", "plan", "S", **F)
cell("abl_windows", "plan", "QS", windows=False, keep=3)
cell("abl_rel", "plan", "QS", rel=0.5, **F)
cell("abl_qlane", "plan", "QS", windows=True, keep=0)
raw = b.lab.base_plans()
cell("abl_r5", "plan", "QS", plans={i: b.parts.low(p) for i, p in raw.items()}, **F)
print("live", b.scores.scored_live)
cell("abl_subq_same_tokens", "plan", "Q", rel=0.0, **F)  # the question alone with no 20 % threshold, so that the cap is filled as with the sub-queries
