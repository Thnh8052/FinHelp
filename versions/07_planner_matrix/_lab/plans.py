"""Part B of RULE.md: how a plan is repaired or re-divided between code and model. A plan = [{"query", "docs"}]."""


def searched(plan, scope):
    return {d for p in plan for d in (p["docs"] or scope)}


def _queries(plan):
    return list(dict.fromkeys(p["query"] for p in plan))


def b1(plan, named, question, scope):
    """Each named document the plan misses gets every query of the plan, then the question."""
    missed = [d for d in named if d not in searched(plan, scope)] if plan else []
    return plan + [{"query": q, "docs": [d]} for d in missed for q in _queries(plan) + [question]]


def b2(plan, named, scope):
    """The code chooses the documents when the question names companies; the model's queries run in each of them."""
    return [{"query": q, "docs": list(named)} for q in _queries(plan)] if named else plan


def b3(plan, named, question, scope, code):
    """Each named document the plan misses gets the queries written by code (code_plan.py), then the question."""
    missed = [d for d in named if d not in searched(plan, scope)] if plan else []
    return plan + [{"query": q, "docs": [d]} for d in missed for q in [*code, question]]
