"""Rerank pairs per question of the final configuration with and without the last search (the question over the chosen reports together).
abl_qlane only set MULTIDOC_QUESTION_KEEP = 0, which still sends the lane to the reranker; here the lane is not sent at all. Replay only, no GPU."""
import json, statistics as st, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import matrix as X
b = X.Bench()  # "live" reads every stored score; no GPU address is set, so a missing pair would fail
F = dict(windows=True, keep=3, write=False)
full = b.run("plan_full_13k (again)", "plan", "QS", **F)
real = b.svc._rerank_items
async def without_last(plan, rankings, scores, top_n, extra=()):
    lanes, more = await real(plan[:-1], rankings[:-1], scores, top_n, extra)
    return lanes + [([], {})], more
b.svc._rerank_items = without_last
cut = b.run("without the shared question lane", "plan", "QS", **F)
p = [(full[i]["pairs"], cut[i]["pairs"], len(full[i]["chunks"]), full[i]["docs"]) for i in full]
docs = sorted({d for *_, d in p})
out = {"questions": len(p), "pairs_full": round(st.mean(x[0] for x in p), 2), "pairs_without": round(st.mean(x[1] for x in p), 2), "saved_mean": round(st.mean(x[0] - x[1] for x in p), 2),
       "saved_median": st.median(x[0] - x[1] for x in p), "saved_max": max(x[0] - x[1] for x in p), "questions_with_0_saved": sum(x[0] == x[1] for x in p),
       "by_docs": {d: [sum(x[3] == d for x in p), round(st.mean(x[0] for x in p if x[3] == d), 1), round(st.mean(x[0] - x[1] for x in p if x[3] == d), 1)] for d in docs},
       "comp_full": sum(r["comp"] for r in full.values()), "comp_without": sum(r["comp"] for r in cut.values()),
       "same_as_stored_full": sum(full[i]["chunks"] == X.load("plan_full_13k")[i]["chunks"] for i in full), "same_as_abl_qlane": sum(cut[i]["chunks"] == X.load("abl_qlane")[i]["chunks"] for i in cut)}
(Path(__file__).parent / "count_pairs.json").write_text(json.dumps(out, indent=1), encoding="utf8"); print(json.dumps(out, indent=1))
