"""Which documents a multi-document question searches, scored at the DOCUMENT level only (no chunks, no GPU, no API): how the code rules
(R5 = catalog_route.r5, G3 = target_scope.decide_targets) and the planner's file choice should be combined (owner 30/11/2026: "R5 decides
the catalog search first, the planner adds what is missing or confirms").

Scored against gold v2 `required_docs` (187 answerable questions):
  full   every required document is searched (the search can only find evidence in documents it searches)
  exact  exactly the required documents
  docs   documents searched per question (each costs searches and rerank pairs) and `extra` = searched but not required
Plans: the Phase 3 snapshot (run 1, all questions), runs 2-3 (30 test questions), the 17/11 plans, and the 17/11 wrong plans
(k3 one required document dropped, k4 one swapped, k5 all swapped; make_wrong_plans_v2.py).

Strategies (S = the set searched):
  planner     the plan's documents (an item without documents = the whole workspace); an empty plan searches nothing
  r5          R5 alone; nothing named = the whole workspace
  g3          G3 alone; unresolved = the whole workspace
  ladder      planner + R5 repair as in production's planned path (empty items take R5's documents; R5's documents the plan misses are added)
  production  G3 first (forced scope: the planner only writes queries) else `ladder`
  r5_first    R5 when it names documents, else the planner
  confirm     R5 and planner: their overlap when they overlap, their union when they disagree completely, the one that exists otherwise
  g3_then_add G3 plus the planner's documents (G3 does not restrict), else `ladder`
Usage: backend/.venv/Scripts/python.exe -X utf8 experiments/scripts/gold_v2/doc_routing_strategies.py
"""
import json
import os
import sys
from pathlib import Path

VERSIONS = Path(__file__).resolve().parents[3]  # was ROOT = parents[3] (versions/, not the production root) + experiments/scripts/retrieval_audit
sys.path.insert(0, str(VERSIONS))
from _shared.datasets import EXP_DIR  # noqa: E402  (versions/_data)
sys.path.insert(0, str(EXP_DIR / "scripts" / "retrieval_audit"))
os.environ.setdefault("SECRET_KEY", "eval-only-not-for-deployment")
import eval_routing_suite as E  # noqa: E402  (backend on sys.path, catalog cards, ScopeDoc builder)
from app.modules.query_router.catalog_route import r5  # noqa: E402
from app.modules.query_router.target_scope import decide_targets  # noqa: E402

EXP = EXP_DIR
nd = E.nd
STRATS = ("planner", "r5", "g3", "ladder", "production", "r5_first", "confirm", "g3_then_add")


def plan_docs(plan, ws):
    if not plan:
        return set()
    return {d for it in plan for d in ([nd(x) for x in it.get("docs") or []] or ws)}


def choose(q, plan, cards):
    ws = [nd(d) for d in q["workspace"]]
    N = set(r5(q["question"], ws, cards) or [])
    G = set(decide_targets(q["question"], [E._scope_doc(d, cards.get(d, {})) for d in ws], None, vi=False).document_ids)
    P = plan_docs(plan, ws)
    if plan:
        filled = {d for it in plan for d in ([nd(x) for x in it.get("docs") or []] or sorted(N) or ws)}
        ladder = filled | N
    else:
        ladder = N or set(ws)  # no plan: the route without a plan (R5, else R4 over the workspace)
    both = (N & P) if (N and P and N & P) else (N | P)
    return {
        "planner": P, "r5": N or set(ws), "g3": G or set(ws), "ladder": ladder,
        "production": G or ladder, "r5_first": N or P, "confirm": both, "g3_then_add": (G | P) if G else ladder,
    }


def score(rows, plans, cards, label):
    out = {s: {"full": 0, "exact": 0, "docs": 0, "extra": 0} for s in STRATS}
    n = 0
    for q in rows:
        if q["financebench_id"] not in plans:
            continue
        n += 1
        R = {nd(d) for d in q["required_docs"]}
        for s, S in choose(q, plans[q["financebench_id"]].get("plan") or [], cards).items():
            o = out[s]
            o["full"] += R <= S
            o["exact"] += S == R
            o["docs"] += len(S)
            o["extra"] += len(S - R)
    print(f"\n== {label} ({n} questions)")
    print(f"  {'strategy':12s} {'full':>12s} {'exact':>12s} {'docs/q':>7s} {'extra/q':>8s}")
    for s in STRATS:
        o = out[s]
        print(f"  {s:12s} {o['full']:4d} ({100 * o['full'] / n:5.1f}%) {o['exact']:4d} ({100 * o['exact'] / n:5.1f}%) {o['docs'] / n:7.2f} {o['extra'] / n:8.2f}")
    return {"n": n, **{s: {k: v for k, v in o.items()} for s, o in out.items()}}


def main():
    cards = E.load_cached_cards()
    gold = [json.loads(l) for l in E.GOLD_V2.read_text(encoding="utf-8").splitlines() if l.strip()]
    ans = [q for q in gold if q.get("required_docs")]
    snap = VERSIONS / "_shared" / "snapshots"
    p3 = json.loads((snap / "gold_v2_plans.json").read_text(encoding="utf-8"))["plans"]
    runs = json.loads((snap / "stability_llm_runs.json").read_text(encoding="utf-8"))["gold_v2_runs"]
    old = json.loads((EXP / "outputs" / "gold_v2" / "plans_v2gold.json").read_text(encoding="utf-8"))["plans"]
    res = {"phase3_run1": score(ans, p3, cards, "Phase 3 plans (run 1)")}
    test_ids = set(runs["run_2"])
    res["test30_run1"] = score([q for q in ans if q["financebench_id"] in test_ids], p3, cards, "30 test questions, run 1")
    for r in ("run_2", "run_3"):
        res[f"test30_{r}"] = score(ans, runs[r], cards, f"30 test questions, {r}")
    res["old_17_11"] = score(ans, old, cards, "17/11 plans")
    for name in ("k3_u0", "k3_u1", "k3_u2", "k3_u3", "k4", "k5"):
        f = EXP / "outputs" / "gold_v2" / f"plans_wrong_{name}.json"
        if f.exists():
            res[f"wrong_{name}"] = score(ans, json.loads(f.read_text(encoding="utf-8"))["plans"], cards, f"wrong plans {name}")
    out = Path(__file__).with_name("doc_routing_strategies.json")  # was EXP/outputs/gold_v2/ (inputs in _data stay read-only)
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("\nsaved", out)


if __name__ == "__main__":
    main()
