"""The plans of every configuration of RULE.md."""
import json

import lab
from plans import b1, b2

os_chdir = lab.os.chdir(lab.M.BACKEND_DIR)
from app.modules.query_router.catalog_route import r5  # noqa: E402

GOLD = {q["financebench_id"]: q for q in lab.gold()}
CARDS = lab.cards()
WS = {i: [lab.nd(d) for d in q["workspace"]] for i, q in GOLD.items()}
NAMED = {i: r5(q["question"], WS[i], {d: CARDS[d] for d in WS[i]}) or [] for i, q in GOLD.items()}


def wrong(name):
    return {i: p.get("plan") or [] for i, p in json.loads((lab.M.EXP_DIR / "outputs" / "gold_v2" / f"plans_wrong_{name}.json").read_text(encoding="utf-8"))["plans"].items()}


def low(plan):
    return [{"query": p["query"], "docs": [lab.nd(d) for d in p["docs"]]} for p in plan]


SETS = {"real": lab.base_plans(), **{n: wrong(n) for n in ("k3_u0", "k3_u1", "k3_u2", "k3_u3", "k4", "k5")}}
REPAIR = {
    "B0": lambda i, p: p,
    "B1": lambda i, p: b1(p, NAMED[i], GOLD[i]["question"], WS[i]),
    "B2": lambda i, p: b2(p, NAMED[i], WS[i]),
}


def plans(cfg, name):
    return {i: REPAIR[cfg](i, low(p)) for i, p in SETS[name].items()}


# ---- part A: the plan written by code
from code_plan import queries, row_labels  # noqa: E402
from app.modules.query_router.catalog_route import company_words  # noqa: E402

_LABELS = {}


def _labels(docs):
    if not _LABELS:
        by = {}
        for c in lab.M.load_audit_chunks("st1024_chandra", "heldout_50"):
            by.setdefault(lab.nd(c["doc_id"]), []).append(c)
        _LABELS.update({d: row_labels(cs) for d, cs in by.items()})
    return set().union(*(_LABELS[d] for d in docs))


def code_names(i):
    return sorted({tuple(company_words(CARDS[d].get("entity") or "")) for d in WS[i]} | {tuple(company_words(a)) for d in WS[i] for a in CARDS[d].get("aliases") or []}, key=len, reverse=True)


def code_queries(i, docs):
    return queries(GOLD[i]["question"], code_names(i), _labels(docs))


def a0(i):
    return [{"query": GOLD[i]["question"], "docs": WS[i]}]


def a1(i):
    return [{"query": GOLD[i]["question"], "docs": NAMED[i] or WS[i]}]


def a2(i):
    docs = NAMED[i] or WS[i]
    return [{"query": q, "docs": docs} for q in code_queries(i, docs)]


from code_plan import headings_plan  # noqa: E402
from plans import b3  # noqa: E402

REPAIR["B3"] = lambda i, p: b3(p, NAMED[i], GOLD[i]["question"], WS[i], code_queries(i, NAMED[i]) if NAMED[i] else [])
SECTION = {c["chunk_id"]: c.get("section") or "" for c in lab.M.load_audit_chunks("st1024_chandra", "heldout_50")}


def a3(i, first_round):
    """a2, plus the section titles of the first 6 excerpts a2 sent, searched in every chosen document."""
    plan = a2(i)
    return plan + [p for p in headings_plan([SECTION[c] for c in first_round["chunks"][:6]], plan[0]["docs"]) if p["query"] not in {x["query"] for x in plan}]
