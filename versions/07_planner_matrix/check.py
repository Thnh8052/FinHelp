"""Checks 1 to 4 of RULE.md, before any new number: python check.py"""
import json
import random
import matrix as X

V = X.Path(r"C:\Users\ThanhDz\Downloads\DATN_Finance\FinAnalyst-AI_production\versions")
old = lambda p: {r["id"]: r["chunks"] for r in map(json.loads, open(V / p, encoding="utf-8"))}  # noqa: E731


def same(name, rows, ref):
    # mdg_b15_012: the runs of 01/12 predate a name-matching fix that is in the frozen tag (one extra Costco report is no longer searched); it is compared
    # with today's run of the unmodified production path instead (09/work/P.jsonl)
    diff = [i for i in rows if rows[i]["chunks"] != ref[i] and not (i == "mdg_b15_012" and name.startswith("final"))]
    print(f"   {name}: {len(rows) - len(diff)}/{len(rows)} questions chunk for chunk", "OK" if not diff else f"DIFFERENT {diff[:5]}", flush=True)
    return not diff


ok = True
b = X.Bench("st1024")
r = b.run("chk_v0a_oldstore", "pool", "Q", dense=1.0, rerank=False, budget=X.SIX, write=False)
ok &= same("shared, vector only", r, old("02_multi_doc/v0_shared_no_planner/old/results/per_question_v0a_dense.jsonl"))
r = b.run("chk_v0b_oldstore", "pool", "Q", dense=1.0, rel=0.0, top=20, limit=20, same_depth=False, budget=X.SIX, write=False)
ok &= same("shared + reranker", r, old("02_multi_doc/v0_shared_no_planner/old/results/per_question_v0b_dense_qwen.jsonl"))
b = X.Bench()
r = b.run("chk_final", "plan", "QS", windows=True, keep=3, write=False)
ok &= same("final configuration", r, old("02_multi_doc/v4_winrank10_chandra/results/per_question.jsonl"))
ok &= same("production path run today", r, {r["id"]: r["chunks"] for r in map(json.loads, open(X.HERE / "_lab/work/P.jsonl", encoding="utf-8"))})
r = b.run("chk_x_budget", "plan", "QS", windows=True, keep=3, budget={**X.CAP, "MULTIDOC_PLANNED_MAX_TOKENS": 8192}, write=False)
ok &= same("final, 8,192 tokens", r, old("02_multi_doc/steps/results/x_budget/per_question.jsonl"))
r = b.run("chk_x_rerank", "plan", "QS", windows=True, keep=3, rerank=False, write=False)
ok &= same("final without reranker", r, old("02_multi_doc/steps/results/x_rerank/per_question.jsonl"))
assert b.scores.scored_live == 0, "the checks must come from the stored scores"
pairs = []
random.seed(17)
for q in random.sample(b.gold, 32):
    pairs += [(q["question"], b.repo.by_id[c]["text"]) for c in old("02_multi_doc/v4_winrank10_chandra/results/per_question.jsonl")[q["financebench_id"]][:4]]
pairs = [p for p in pairs if (X.hashlib.sha1(p[0].encode()).hexdigest(), X.hashlib.sha1(p[1].encode()).hexdigest()) in b.scores.scores][:96]
live = b.scores.client.rerank(pairs)
d = [abs(x - b.scores.get(*p)) for x, p in zip(live, pairs)]
print(f"   GPU today against stored scores: {len(d)} pairs, mean {sum(d) / len(d):.5f}, max {max(d):.5f}")
ok &= max(d) <= 0.02 and len(d) >= 64
print("ALL CHECKS PASS" if ok else "CHECKS FAILED")
