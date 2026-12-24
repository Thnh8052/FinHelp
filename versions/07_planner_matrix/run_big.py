"""Whole stores of 84 and 134 reports, and what the planner's assignment of sub-queries is worth. GPU only, no paid call.
python run_big.py assign | 84 | 134 [count]        (LAB_GPU_URL = address of the GPU worker)

RULE, written before the runs (24/12/2026)
assign   187 questions in their notebook, final configuration, one change: the reports stay those the planner chose, but every sub-query is searched in every one of them
         ("spread") instead of only in the reports the planner gave it ("assigned", results/plan_full_13k.jsonl). 13,000 tokens is the main comparison; 8,192 tokens and 6 excerpts are
         secondary. The assignment is called useful only if the 95 % interval of the paired difference excludes 0.
84       the 84 FinanceBench reports, 150 questions (one report needed each), the stored sub-queries of the one-report path.
134      the 84 and the 50 reports together: the 161 MultiDoc questions of run_store50.py and the 150 FinanceBench questions, each minus those for which the reports added by the other
         set hold a report of the same company and of a year the question asks (two reports could then be right).
Arms as in run_store50.py: shared_Q, shared_QS, code, gold (reports known in advance). All through the several-report search, hybrid, windows, 13,000 tokens: FinanceBench figures are
therefore not those of the one-report path of the thesis. Evidence rule: the page rule of MultiDoc for both sets.
Catalog of the 84 reports: a stand-in built from the file names (company, year, quarter, type), with the company name of the 50-report catalog when the company is in both. It has no
reading error, so code is measured at its best there.
code is said to beat shared search only if the 95 % interval of the paired difference with the better shared arm excludes 0. Everything is reported whatever the direction."""
import json
import re
import sys
import time
import matrix as X

import lab  # noqa: E402

WHAT, COUNT = sys.argv[1], "count" in sys.argv[2:]
OLD, WORK = lab.QWEN, X.HERE / "work"
lab.QWEN = WORK / f"qwen_store_big_{WHAT}.jsonl"
b = X.Bench()
M, nd, np = b.M, lab.nd, b.M.np
for p in (OLD, *sorted(WORK.glob("qwen_store_*.jsonl")), WORK / "qwen_fb.jsonl", M.SNAPSHOTS_DIR / "qwen_scores_fb150.jsonl"):
    b.scores._load_file(p)
from _shared.datasets import load_fb150  # noqa: E402
from _shared.gpu_client import sha1  # noqa: E402
from app.modules.query_router.catalog_route import company_matches, question_years, r5  # noqa: E402
F = dict(windows=True, keep=3)


def cells(todo):
    """Score what `todo` = [(tag, args, kwargs)] will ask for in large batches, then run it for good."""
    for _ in range(6):
        b.scores.mode = "probe"
        b.scores.missing.clear()
        b.reranker.used_pairs.clear()
        for tag, a, k in todo:
            b.run("probe " + tag, *a, write=False, **k)
        used = list(dict.fromkeys(b.reranker.used_pairs))
        lack = sorted((p for p in used if (sha1(p[0]), sha1(p[1])) in b.scores.missing), key=lambda p: len(p[1]))
        print(f"{len(lack)} pairs missing of {len(used)}", flush=True)
        if COUNT:
            return
        for p in lack:
            b.scores.scores.pop((sha1(p[0]), sha1(p[1])))
        b.scores.mode = "live"
        t = time.time()
        for i in range(0, len(lack), 1024):
            b.scores.ensure_pairs(lack[i:i + 1024])
            print(f"  {min(i + 1024, len(lack))}/{len(lack)}  {min(i + 1024, len(lack)) / (time.time() - t):.1f} pairs/s", flush=True)
        if not lack:
            break
    n = b.scores.scored_live
    for tag, a, k in todo:
        b.run(tag, *a, **k)
    assert b.scores.scored_live == n, "a pair was left out of the batches"


base = lambda d: re.sub(r"_\d{4}.*", "", d)  # noqa: E731


def cards84():
    fifty = {base(nd(k)): v for k, v in lab.cards().items()}
    raw = {}
    for q in load_fb150():
        d = q["doc_name"]
        y, qu, ty = re.search(r"_(\d{4})(?:Q(\d))?_(.+)$", d).groups()
        raw[nd(d)] = {"doc": d, "meta": {"company_name": q["company"], "report_type": next((t for t in ("10-K", "10-Q", "8-K") if t.replace("-", "") in ty), "Earnings release"), "fiscal_year": int(y),
                                         "fiscal_quarter": int(qu) if qu else None, "years_covered": [int(y) - k for k in range(3)] if "10K" in ty else []}}
    out = {}
    for k, v in M.production_cards(raw).items():
        f = fifty.get(base(nd(k)))
        out[nd(k)] = {**v, "entity": f["entity"], "aliases": f.get("aliases") or [], "ticker": f.get("ticker")} if f else v
    return out


def fb_questions():
    subs = json.loads((M.SNAPSHOTS_DIR / "fb150_subqueries.json").read_text(encoding="utf-8"))["items"]
    out = []
    for q in load_fb150():
        i = q["financebench_id"]
        out.append({**q, "required_docs": [q["doc_name"]], "structure": q["question_type"], "provenance": {"split": "FinanceBench"}})
        b.plans[i] = [{"query": s, "docs": [nd(q["doc_name"])]} for s in subs[i]["queries"]]
    return out


def tied(q, cards):
    return bool(re.search(r"selected|workspace|filings? (?:available|provided)|in the filings|across all|each of the|most recent|latest", q["question"], re.I)) or not company_matches(q["question"], cards)


def store(names):
    """Puts the reports of `names` behind the search."""
    chunks, dense = [], []
    for s in names:
        cs = M.load_audit_chunks("st1024_chandra", s)
        dense.append(M.load_or_rebuild_audit_dense(M.EMB_AUDIT_DIR / "st1024_chandra" / s, cs)[0])
        chunks += cs
    by = {}
    for i, c in enumerate(chunks):
        by.setdefault(nd(c["doc_id"]), []).append(i)
    by = {d: np.asarray(v, dtype=np.int32) for d, v in by.items()}
    b.chunks, b.by_doc, b.index, b.repo, b.store = chunks, by, M.InMemoryIndex(np.concatenate(dense), chunks, by), M.InMemoryChunkRepo(chunks, by), M.GoldV2Store(chunks)
    b.svc.retriever, b.svc.chunk_repo = b.index, b.repo
    return sorted(by)


def spread(choose):
    return {q["financebench_id"]: [{"query": s, "docs": choose(q)} for s in dict.fromkeys(p["query"] for p in b.plans[q["financebench_id"]]) if s != q["question"]] for q in b.gold}


if WHAT == "assign":
    plans = spread(lambda q: list(dict.fromkeys(d for p in b.plans[q["financebench_id"]] for d in (p["docs"] or b.parts.WS[q["financebench_id"]]))))
    cells([(f"spread_{n}", ("plan", "QS"), {"plans": plans, "budget": c, **F}) for n, c in (("13k", X.CAP), ("8192", {**X.CAP, "MULTIDOC_PLANNED_MAX_TOKENS": 8192}), ("6", X.SIX))])
else:
    c50, c84 = {nd(k): v for k, v in lab.cards().items()}, cards84()
    multi, fb = [q for q in b.gold if not tied(q, list(c50.values()))], fb_questions()
    assert (len(c50), len(c84), len(multi), len(fb)) == (50, 84, 161, 150)

    def twice(q, others):
        ys, cos = question_years(q["question"], ranges=True), {base(nd(d)) for d in q["required_docs"]}
        return any(base(d) in cos and c.get("fiscal_year") in ys for d, c in others.items())
    if WHAT == "84":
        cards, b.gold, scope = c84, fb, store(["eval_84"])
    else:
        cards, b.gold, scope = {**c84, **c50}, [q for q in multi if not twice(q, c84)] + [q for q in fb if not twice(q, c50)], store(["eval_84", "heldout_50"])
    assert set(scope) == set(cards)
    print("questions:", sum(q["provenance"]["split"] != "FinanceBench" for q in b.gold), "MultiDoc,", sum(q["provenance"]["split"] == "FinanceBench" for q in b.gold), "FinanceBench", flush=True)
    need = {q["financebench_id"]: sorted({nd(d) for d in q["required_docs"]}) for q in b.gold}
    code = {q["financebench_id"]: r5(q["question"], scope, cards) or scope for q in b.gold}
    (X.HERE / "results" / f"big{WHAT}_choice.json").write_text(json.dumps({"code": code, "need": need}, indent=0), encoding="utf-8")
    n = f"big{WHAT}"
    cells([(f"{n}_gold", ("plan", "QS"), {"plans": spread(lambda q: need[q["financebench_id"]]), "scope": scope, **F}), (f"{n}_code", ("plan", "QS"), {"plans": spread(lambda q: code[q["financebench_id"]]), "scope": scope, **F}),
           (f"{n}_shared_Q", ("pool", "Q"), {"scope": scope, **F}), (f"{n}_shared_QS", ("pool", "QS"), {"scope": scope, **F})])
print("pairs scored on the GPU:", b.scores.scored_live, flush=True)
