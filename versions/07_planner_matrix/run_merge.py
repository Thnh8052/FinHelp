"""Ablation: how the lanes are merged. Final configuration, one change only: the excerpts the lanes keep (same threshold, same question lane of 3, same 13,000-token cap)
are taken by reranker score over all lanes instead of round robin. Stored scores only (replay): no GPU, no API.
RULE, written before the run (24/12/2026): report all 187, dev, test, paired difference with 95 % CI and exact sign test, whatever the direction. Round robin is claimed as useful
only if the interval excludes 0. The unchanged configuration must first reproduce results/plan_full_13k.jsonl excerpt for excerpt."""
import matrix as X

b = X.Bench(mode="replay")
for p in (b.M.SNAPSHOTS_DIR / "qwen_scores_gold_v2.jsonl", b.M.EXP_DIR / "outputs" / "retrieval_audit" / "cache" / "gold_v2_qwen_scores.jsonl"):
    b.scores._load_file(p)  # replay mode reads only _lab/work/qwen.jsonl; the older scores are added in memory, nothing is written
F = dict(windows=True, keep=3)
ref = X.load("plan_full_13k")
base = b.run("chk_final_again", "plan", "QS", write=False, **F)
same = sum(base[i]["chunks"] == ref[i]["chunks"] for i in ref)
print("final reproduced:", same, "/", len(ref))
assert same == len(ref)

HS = b.HS
original = HS.allocate_planned


def by_score(lanes, tokens, max_chunks, max_tokens):
    kept = [HS._near_best(r, sc) for r, sc in lanes]
    kept[-1] = kept[-1][: b.settings.MULTIDOC_QUESTION_KEEP]
    best = {}
    for ids, (_, sc) in zip(kept, lanes):
        for c in ids:
            best[c] = max(best.get(c, -1.0), sc.get(c, 0.0))
    out, used = [], 0
    for c in sorted(best, key=lambda c: -best[c])[:max_chunks]:
        if out and used + tokens.get(c, 0) > max_tokens:
            break
        out.append(c)
        used += tokens.get(c, 0)
    return out


HS.allocate_planned = by_score
try:
    b.run("abl_roundrobin", "plan", "QS", **F)
    b.run("abl_roundrobin_8192", "plan", "QS", budget={**X.CAP, "MULTIDOC_PLANNED_MAX_TOKENS": 8192}, **F)
    b.run("abl_roundrobin_6", "plan", "QS", budget=X.SIX, **F)
finally:
    HS.allocate_planned = original
print("live pairs", b.scores.scored_live, "missing", len(b.scores.missing))
