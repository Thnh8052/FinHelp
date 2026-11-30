"""G3 suggests, it no longer forces the search scope from company names (owner 01/12/2026: settle on "planner + R5" = ladder v4, G3 kept as a
suggestion so its understood line, its notes and the topic move stay).

Over several selected reports, target_scope.decide_targets resolving the named companies (rule "resolved") used to become the whole search
scope, so the planner could not add a report it missed: on gold v2 that covered every required document in 95.7 % of 187 questions against
99.5 % for the planner with the R5 lane, and 99.5 % (exact 97.3 %) when G3's reports are only added as question lanes
(experiments/scripts/gold_v2/doc_routing_strategies.py, "g3_then_add"; docs/VERSION_4/TRIED.md KH-23). Reports the user tagged (@file, the
chooser) still force the scope; a single selected report is the whole scope anyway."""
from app.core.config import settings
from app.modules.chat import retrieval_step
from app.modules.query_router.planner import PlanItem
from tests.test_input_policy import _doc, _orchestrator

AMD = _doc("amd", "amd24.pdf", company_name="Advanced Micro Devices, Inc.", fiscal_year=2024, report_type="10-K")
NV = _doc("nv", "nv24.pdf", company_name="NVIDIA Corporation", fiscal_year=2024, report_type="10-K")


def _capture(orch, monkeypatch):
    seen = {}
    real = orch.retrieve

    async def retrieve(query, notebook_id, scope, forced=None, suggested=None, **kw):
        seen.update(forced=forced, suggested=suggested)
        return await real(query, notebook_id, scope, forced, suggested=suggested, **kw)

    monkeypatch.setattr(orch, "retrieve", retrieve)
    return seen


async def test_a_named_company_over_several_reports_is_suggested_not_forced(monkeypatch):
    orch, _ = _orchestrator([AMD, NV], monkeypatch)
    seen = _capture(orch, monkeypatch)
    r = await orch.execute_query("What was AMD's revenue in 2024?", "nb", document_ids=["amd", "nv"])
    assert not seen["forced"] and seen["suggested"] == ["amd"]
    assert r["trace"]["targets"] == {"rule": "resolved", "documents": ["amd"]}  # the understood line and notes stay G3's


async def test_tagged_reports_still_force_the_scope(monkeypatch):
    orch, _ = _orchestrator([AMD, NV], monkeypatch)
    seen = _capture(orch, monkeypatch)
    r = await orch.execute_query("What was the revenue in 2024?", "nb", document_ids=["amd", "nv"], mentions=["nv"])
    assert seen["forced"] == ["nv"] and not seen["suggested"] and r["trace"]["targets"]["rule"] == "mentions"


async def test_a_single_report_is_forced_as_before(monkeypatch):
    orch, _ = _orchestrator([AMD], monkeypatch)
    seen = _capture(orch, monkeypatch)
    await orch.execute_query("What was AMD's revenue in 2024?", "nb", document_ids=["amd"])
    assert seen["forced"] == ["amd"] and not seen["suggested"]


# ---------------------------------------------------------------- in the search: the planner keeps the whole scope, a suggested report gets the question lane
async def _search(monkeypatch, question, plan, suggested):
    seen = {}

    class FakeSearch:
        async def retrieve_planned(self, q, plan_items, notebook_id, scope_ids, **kwargs):
            seen.update(plan=[(p.query, p.document_ids) for p in plan_items], scope=list(scope_ids))
            return [{"chunk_id": "c1", "document_id": "nv", "page": 1, "content": "x", "score": 0.9}]

    async def planned(query, catalog):
        return plan

    monkeypatch.setattr(retrieval_step, "plan_multi_doc", planned)
    monkeypatch.setattr(settings, "MULTIDOC_ENABLED", True)
    res = await retrieval_step.retrieve_for_scope(FakeSearch(), question, "nb", [AMD, NV], suggested=suggested)
    return seen, res


async def test_the_planner_keeps_every_report_and_a_suggested_one_it_skips_gets_the_question(monkeypatch):
    q = "Compare the revenue in 2024"  # names no company, so R5 adds nothing: the lane below is the suggestion's
    seen, res = await _search(monkeypatch, q, [PlanItem("revenue", ["nv"])], ["amd"])
    assert seen["scope"] == ["amd", "nv"] and seen["plan"] == [("revenue", ["nv"]), (q, ["amd"])]
    assert res.routing == "planner" and res.missing == ["amd"]  # the suggested report gave no chunk: the answer says so, as for a forced one


async def test_an_empty_plan_is_vetoed_for_the_suggested_reports_only(monkeypatch):
    q = "Compare the revenue in 2024"
    seen, res = await _search(monkeypatch, q, [], ["amd"])
    assert seen["plan"] == [(q, ["amd"])] and res.routing == "targets_question"
