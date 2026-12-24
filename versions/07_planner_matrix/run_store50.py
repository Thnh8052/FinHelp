"""Choosing reports on the WHOLE store of 50 reports (no notebook): shared search against reports chosen by code. GPU only, no paid call.
python run_store50.py gate | gold code | shared_Q shared_QS     (LAB_GPU_URL = address of the GPU worker)

RULE, written before the run (24/12/2026)
- Questions: MultiDoc questions with evidence, minus those whose answer depends on the notebook ("the selected filings", "most recent", no company named): 161 expected.
- Every arm: same sub-queries (the stored ones of the planner, which carry no company name), hybrid search, reranking with windows, 3 excerpts kept for the question, 13,000 tokens.
  Only the reports searched differ:
    shared_Q   all 50 reports, the question alone
    shared_QS  all 50 reports, the question and the sub-queries
    code       the reports code picks out of the 50 by company name and year (r5 on the 50 catalog cards)
    gold       the reports the question needs, known in advance: the ceiling of any choice, not a method
- Reported for each arm whatever the direction: reports needed, reports chosen, exact choice, reports present in the excerpts sent, all needed reports present, PageCompl, split dev / test.
- code is said to beat shared search only if the 95 % interval of the paired difference with the BETTER of the two shared arms excludes 0.
- Before anything new: the final configuration must reproduce results/plan_full_13k.jsonl excerpt for excerpt with 0 pair scored on the GPU, and the worker must agree with 128 stored scores."""
import json
import random
import re
import sys
import matrix as X

import lab  # noqa: E402

OLD = lab.QWEN
lab.QWEN = X.HERE / "work" / f"qwen_store_{'_'.join(sys.argv[1:]) or 'gate'}.jsonl"  # new scores go to their own file, one per process; the older files are only read
b = X.Bench()
b.scores._load_file(OLD)
for p in sorted((X.HERE / "work").glob("qwen_store_*.jsonl")):
    b.scores._load_file(p)  # pairs scored by an earlier process or by warm_store50.py
F = dict(windows=True, keep=3)
NAME = "big50"


def gate():
    ref, now = X.load("plan_full_13k"), b.run("gate", "plan", "QS", write=False, **F)
    same = sum(now[i]["chunks"] == ref[i]["chunks"] for i in ref)
    print("final configuration reproduced:", same, "/", len(ref), " pairs scored on the GPU:", b.scores.scored_live, flush=True)
    assert same == len(ref) and b.scores.scored_live == 0
    pairs = random.Random(20261224).sample(list(dict.fromkeys(b.reranker.used_pairs)), 128)
    new = b.scores.client.rerank(pairs)
    print("worker against stored scores, largest difference:", max(abs(s - b.scores.get(*p)) for s, p in zip(new, pairs)), flush=True)


from app.modules.query_router.catalog_route import company_matches, r5  # noqa: E402
CARDS = {lab.nd(k): v for k, v in lab.cards().items()}
ALL = sorted(b.by_doc)
assert set(ALL) == set(CARDS) and len(ALL) == 50


def tied(q):
    return bool(re.search(r"selected|workspace|filings? (?:available|provided)|in the filings|across all|each of the|most recent|latest", q["question"], re.I)) or not company_matches(q["question"], list(CARDS.values()))


def plans(choose):
    out = {}
    for q in b.gold:
        i = q["financebench_id"]
        subs = [s for s in dict.fromkeys(p["query"] for p in b.plans[i]) if s != q["question"]]
        out[i] = [{"query": s, "docs": choose(q)} for s in subs]
    return out


if __name__ == "__main__":
    todo = sys.argv[1:]
    assert todo and set(todo) <= {"gate", "gold", "code", "shared_Q", "shared_QS"}
    if "gate" in todo:
        gate()
    b.gold = [q for q in b.gold if not tied(q)]
    assert len(b.gold) == 161
    need = {q["financebench_id"]: sorted({lab.nd(d) for d in q["required_docs"]}) for q in b.gold}
    code = {q["financebench_id"]: r5(q["question"], ALL, CARDS) or ALL for q in b.gold}
    if "code" in todo:
        (X.HERE / "results" / f"{NAME}_choice.json").write_text(json.dumps({"code": code, "need": need}, indent=0), encoding="utf-8")
        b.run(f"{NAME}_code", "plan", "QS", plans=plans(lambda q: code[q["financebench_id"]]), scope=ALL, **F)
    if "gold" in todo:
        b.run(f"{NAME}_gold", "plan", "QS", plans=plans(lambda q: need[q["financebench_id"]]), scope=ALL, **F)
    if "shared_Q" in todo:
        b.run(f"{NAME}_shared_Q", "pool", "Q", scope=ALL, **F)
    if "shared_QS" in todo:
        b.run(f"{NAME}_shared_QS", "pool", "QS", scope=ALL, **F)
    print("pairs scored on the GPU:", b.scores.scored_live, " missing:", len(b.scores.missing), flush=True)
