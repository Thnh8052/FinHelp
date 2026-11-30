"""TDD suite for Direction A upgrades:
1. Global company normalization (Unicode accents, international suffixes, investor nicknames/acronyms, uppercase guard on 2-letter codes,
   lowercase >= 2-word ORDINARY phrases without prose false positives).
2. General English R5 & G3 upgrades (per-company clause pairing, comparative years_covered fallback, Safe Filter Relaxation on empty/unverified/rule
   catalogs, empty-entity rescue via name_candidates excluding auditors, non-SEC annual forms in target_resolver).
3. Planner KH-18 Full R5 repair (reuses Planner sub-queries adapted cleanly to missed docs); R4 stays the old measured route (the R4 emergency
   fallback with a decomposer call was removed unmeasured 30/11/2026).
"""
import types

import pytest

from app.core.config import settings
from app.modules.chat import retrieval_step
from app.modules.chat.scope import catalog_card, scope_doc
from app.modules.documents.document import DocumentMetadata, DocumentRecord
from app.modules.query_router.catalog_route import company_key, company_matches, r5
from app.modules.query_router.planner import PlanItem
from app.modules.query_router.target_resolver import Filing, Target, resolve
from app.modules.query_router.target_scope import ScopeDoc, decide_targets
from app.modules.retrieval.hybrid_search import HybridSearchService
from app.modules.retrieval.term_cache import TERMS


def _card(entity, ticker=None, aliases=(), **extra):
    return {"entity": entity, "aliases": list(aliases), "ticker": ticker, **extra}


def _lvl(question, entity, **kw):
    return company_matches(question, [_card(entity, **kw)]).get(0, 0)


def _sdoc(doc_id, entity, fy=None, *, ticker=None, fq=None, form="annual financial statements", end=None, covered=(),
          source=None, unverified=(), confirmed=False, name_candidates=()):
    card = {
        "entity": entity or "",
        "aliases": [],
        "ticker": ticker,
        "period": f"FY{fy}" if fy else "",
        "fiscal_year": fy,
        "fiscal_quarter": fq,
        "years_covered": list(covered),
        "catalog_source": source,
        "catalog_unverified": list(unverified),
        "catalog_confirmed": confirmed,
        "name_candidates": list(name_candidates),
    }
    label = f"{entity or doc_id} | {form}" + (f" | FY{fy}" if fy else "")
    return ScopeDoc(doc_id, label, card, Filing(doc_id, entity or doc_id, form, fy, fq, None, end), list(covered))


# ---------------------------------------------------------------- 1. General normalization, nicknames, suffixes, Unicode
@pytest.mark.parametrize("a, b, same", [
    ("L'Or\u00e9al S.A.", "L'Oreal SA", True),
    ("Nestl\u00e9 S.A.", "Nestle AG", True),
    ("Robert Bosch GmbH", "Robert Bosch", True),
    ("SAP SE", "SAP", True),
    ("BP p.l.c.", "BP PLC", True),
    ("Infosys Limited", "Infosys Oyj", True),
])
def test_international_legal_suffixes_and_accents_share_company_key(a, b, same):
    assert (company_key(a) == company_key(b)) is same


@pytest.mark.parametrize("question, entity", [
    ("What was Coke's operating income in 2023?", "The Coca-Cola Company"),
    ("How much revenue did coca report in 2023?", "The Coca-Cola Company"),
    ("How did J&J perform in 2023?", "Johnson & Johnson"),
    ("What was P&G's net earnings in 2023?", "The Procter & Gamble Company"),
    ("What was BofA's net interest income in 2023?", "Bank of America Corporation"),
    ("Compare GS and MS fees in 2023", "The Goldman Sachs Group, Inc."),
    ("Compare GS and MS fees in 2023", "Morgan Stanley"),
    ("How much free cash flow did GE generate in 2023?", "General Electric Company"),
    ("What were Google's cloud revenues in 2023?", "Alphabet Inc."),
    ("How did Facebook perform in 2023?", "Meta Platforms, Inc."),
    ("What was AWS operating margin in 2024?", "Amazon.com, Inc."),
    ("How much revenue did Azure generate in 2024?", "Microsoft Corporation"),
    ("What was Infy revenue growth in 2025?", "Infosys Limited"),
    ("How much capex did TSMC report in 2024?", "Taiwan Semiconductor Manufacturing Company Limited"),
    ("What was L'Oreal operating profit in 2024?", "L'Or\u00e9al S.A."),
    ("Compare Louis Vuitton and Nestle in 2024", "LVMH Mo\u00ebt Hennessy Louis Vuitton SE"),
    ("Compare Shell and BP capital expenditure in 2024", "BP p.l.c."),
    ("what was best buy's revenue in 2019?", "Best Buy Co., Inc."),
    ("compare general motors and best buy in 2019", "General Motors Company"),
])
def test_investor_nicknames_acronyms_unicode_and_lowercase_phrases_match(question, entity):
    assert _lvl(question, entity) > 0


@pytest.mark.parametrize("question, entity", [
    ("Compare gs and ms revenue in lowercase", "The Goldman Sachs Group, Inc."),
    ("Compare gs and ms revenue in lowercase", "Morgan Stanley"),
    ("How does bp affect cash flow in lowercase?", "BP p.l.c."),
    ("do not target general sales growth", "Target Corporation"),
    ("do not target general sales growth", "General Motors Company"),
    ("do not target general sales growth", "Salesforce, Inc."),
    ("What is the return on capital one year later?", "Capital One Financial Corporation"),
    ("What was Coke's revenue?", "Coca-Cola Consolidated, Inc."),
])
def test_short_code_casing_and_ordinary_prose_guards_prevent_false_positives(question, entity):
    assert _lvl(question, entity) == 0


# ---------------------------------------------------------------- 2. R5, clause pairing, G3 & Safe Filter Relaxation
def test_r5_clause_pairing_and_comparative_years_covered():
    cards = {
        "aapl22": _card("Apple Inc.", period="FY2022", fiscal_year=2022, years_covered=[2022, 2021]),
        "aapl23": _card("Apple Inc.", period="FY2023", fiscal_year=2023, years_covered=[2023, 2022]),
        "msft22": _card("Microsoft Corporation", period="FY2022", fiscal_year=2022, years_covered=[2022, 2021]),
        "msft23": _card("Microsoft Corporation", period="FY2023", fiscal_year=2023, years_covered=[2023, 2022]),
    }
    assert sorted(r5("Compare Apple 2022 revenue and Microsoft 2023 revenue", list(cards), cards)) == ["aapl22", "msft23"]

    cards2 = {
        "jnj18": _card("Johnson & Johnson", period="FY2018", fiscal_year=2018, years_covered=[2018, 2017]),
        "cvs15": _card("CVS Health Corporation", period="FY2015", fiscal_year=2015, years_covered=[2015, 2014]),
        "cvs18": _card("CVS Health Corporation", period="FY2018", fiscal_year=2018, years_covered=[2018, 2017]),
    }
    got = r5("What was Johnson & Johnson's FY2018 revenue, and describe CVS Health's Omnicare acquisition goodwill?", list(cards2), cards2)
    assert set(["jnj18", "cvs15"]) <= set(got)

    cards3 = {
        "ko19": _card("The Coca-Cola Company", period="FY2019", fiscal_year=2019, years_covered=[2019, 2018, 2017]),
        "pep17": _card("PepsiCo, Inc.", period="FY2017", fiscal_year=2017, years_covered=[2017, 2016]),
    }
    assert sorted(r5("Compare Coca-Cola and PepsiCo revenue in 2017", list(cards3), cards3)) == ["ko19", "pep17"]


def test_r5_and_g3_relax_unverified_and_rule_years_and_rescue_empty_entity_via_name_candidates():
    ws = ["crm_bad", "intc23"]
    cards = {
        "crm_bad": _card("Salesforce, Inc.", period="FY2022", fiscal_year=2022, fiscal_quarter=3,
                         years_covered=[2022, 2021], catalog_source="model", catalog_unverified=["fiscal_year"]),
        "crm_ok": _card("Salesforce, Inc.", period="FY2024", fiscal_year=2024, fiscal_quarter=2,
                        years_covered=[2024, 2023], catalog_source="model", catalog_unverified=[]),
        "intc23": _card("Intel Corporation", period="FY2023", fiscal_year=2023, fiscal_quarter=3, years_covered=[2023]),
    }
    assert "crm_bad" in r5("What was Salesforce Q3 2023 revenue?", ["crm_bad", "crm_ok", "intc23"], cards)

    docs = [
        _sdoc("crm_bad", "Salesforce, Inc.", 2022, fq=3, form="10-Q", covered=[2022, 2021], source="model", unverified=["fiscal_year"]),
        _sdoc("crm_ok", "Salesforce, Inc.", 2024, fq=2, form="earnings release", covered=[2024, 2023], source="model", unverified=[]),
        _sdoc("intc23", "Intel Corporation", 2023, fq=3, form="10-Q", covered=[2023]),
    ]
    g3 = decide_targets("What was Salesforce Q3 2023 revenue?", docs, None, vi=False)
    assert "crm_bad" in g3.document_ids

    # Empty catalog entity + auditor candidate ignored: R5 rescues via name_candidates, G3 leaves to planner
    empty_cards = {
        "pep_empty": _card("", period="", fiscal_year=None, catalog_source="rule",
                           catalog_unverified=["entity", "period_end"],
                           name_candidates=["Deloitte & Touche LLP", "PepsiCo, Inc."]),
        "ko23": _card("The Coca-Cola Company", period="FY2023", fiscal_year=2023, years_covered=[2023]),
    }
    assert r5("What was Pepsi's net revenue in 2023?", ["pep_empty", "ko23"], empty_cards) == ["pep_empty"]
    empty_docs = [
        _sdoc("pep_empty", "", None, source="rule", unverified=["entity", "period_end"], name_candidates=["Deloitte & Touche LLP", "PepsiCo, Inc."]),
        _sdoc("ko23", "The Coca-Cola Company", 2023, covered=[2023]),
    ]
    assert decide_targets("What was Pepsi's net revenue in 2023?", empty_docs, None, vi=False).document_ids == []


def test_catalog_card_carries_uncertainty_and_candidates_and_resolver_supports_nonsec_annual():
    rec = DocumentRecord(
        document_id="d1", notebook_id="nb", file_name="sap.pdf", file_size_bytes=10, file_path="p",
        metadata=DocumentMetadata(company_name="SAP SE", report_type="annual financial statements", fiscal_year=2024,
                                  catalog_source="rule", catalog_unverified=["fiscal_year"],
                                  name_candidates=[{"name": "SAP SE", "pages": [1, 2]}]),
    )
    card = catalog_card(rec)
    assert card["catalog_source"] == "rule" and card["catalog_unverified"] == ["fiscal_year"]
    assert card["name_candidates"] == ["SAP SE"]
    assert scope_doc(rec).card["name_candidates"] == ["SAP SE"]

    # target_resolver aligns non-SEC annual financial statements alongside 10-K
    filings = [
        Filing("sap24", "SAP SE", "annual financial statements", 2024, None, 2024, "2024-12-31"),
        Filing("sap24_er", "SAP SE", "earnings release", 2024, None, 2024, "2024-12-31"),
    ]
    assert resolve([Target("SAP SE", 2024)], filings)[0].document_ids == ["sap24"]


# ---------------------------------------------------------------- 3. KH-18 R5 repair & R4
async def test_kh18_r5_searches_a_missed_named_doc_with_the_question_only(monkeypatch):
    """A named document the plan misses gets ONE search with the question (KH-18). The "full R5" that also gave it the planner's sub-queries with
    the company renamed was measured 30/11/2026 on Gold v2 (versions/, same plans): +0/-2 questions and +8 % rerank pairs (its extra lanes pushed
    the evidence out of the chunk budget), so it was removed at the owner's request."""
    seen = {}

    class FakeSearch:
        async def retrieve_planned(self, question, plan, notebook_id, scope_ids, **kwargs):
            seen["plan"] = [(p.query, p.document_ids) for p in plan]
            return [{"chunk_id": "c1", "document_id": "d1", "page": 1, "content": "x", "score": 0.9}]

    docs = [
        DocumentRecord(document_id="d1", notebook_id="nb", file_name="ko.pdf", file_size_bytes=1, file_path="p",
                       metadata=DocumentMetadata(company_name="The Coca-Cola Company", report_type="10-K", fiscal_year=2023, period_end="2023-12-31")),
        DocumentRecord(document_id="d2", notebook_id="nb", file_name="pep.pdf", file_size_bytes=1, file_path="p",
                       metadata=DocumentMetadata(company_name="PepsiCo, Inc.", report_type="10-K", fiscal_year=2023, period_end="2023-12-31")),
    ]

    async def plan_missed(query, catalog):
        return [PlanItem("Coca-Cola operating income and net revenues", ["d1"])]

    monkeypatch.setattr(retrieval_step, "plan_multi_doc", plan_missed)
    monkeypatch.setattr(settings, "MULTIDOC_ENABLED", True)
    q = "Compare Coke and Pepsi operating income in 2023"
    await retrieval_step.retrieve_for_scope(FakeSearch(), q, "nb", docs)
    d2_queries = [pq for pq, pd in seen["plan"] if "d2" in pd]
    assert d2_queries == [q]  # the question alone, no renamed planner sub-query
    assert seen["plan"] == [("Coca-Cola operating income and net revenues", ["d1"]), (q, ["d2"])]


async def test_r4_stays_the_measured_route_without_a_model_call_and_within_the_old_budget(monkeypatch):
    """R4 runs only when the planner failed (owner 30/11/2026: keep the old, measured R4): no decomposer call (the model is the thing that just
    failed) and the usual MULTIDOC_MAX_TOKENS budget, not an emergency one."""
    decomposed_calls = []

    async def fake_decompose(q):
        decomposed_calls.append(q)
        return q, ["consolidated revenue", "operating profit"]

    async def broken_plan(q, catalog):
        from app.modules.query_router.planner import PlanUnavailable
        raise PlanUnavailable("down")

    class _Embedder:
        async def embed_queries(self, queries):
            return [[0.0] for _ in queries]

    class _Retriever:
        def __init__(self):
            self.queries_count = 0

        async def search_vectors(self, vectors, notebook_id, document_id=None, limit=5, per_vector_documents=None):
            self.queries_count = len(vectors)
            return [[{"chunk_id": f"c_{docs[0]}_1", "score": 0.9}, {"chunk_id": f"c_{docs[0]}_2", "score": 0.8}] for docs in per_vector_documents]

    class _Chunks:
        async def get_text_by_document(self, document_ids):
            return {d: {f"c_{d}_1": ("revenue 100", 5000), f"c_{d}_2": ("profit 20", 3500)} for d in document_ids}

        async def get_chunks_by_ids(self, ids):
            return [types.SimpleNamespace(chunk_id=i, document_id=i.split("_")[1], page=1, section=None,
                                          chunk_type="text", token_count=5000 if i.endswith("_1") else 3500,
                                          content="revenue 100 " * 20, concept_ids=[]) for i in ids]

    class _Reranker:
        async def score_pairs(self, pairs):
            return [0.9 for _ in pairs]

    TERMS.clear()
    svc = HybridSearchService.__new__(HybridSearchService)
    svc.embedder, svc.retriever, svc.chunk_repo, svc.reranker = _Embedder(), _Retriever(), _Chunks(), _Reranker()
    svc._qwen = {}

    docs = [
        DocumentRecord(document_id="d1", notebook_id="nb", file_name="a.pdf", file_size_bytes=1, file_path="p",
                       metadata=DocumentMetadata(company_name="Alpha Holdings Ltd", years_covered=[2024])),
        DocumentRecord(document_id="d2", notebook_id="nb", file_name="b.pdf", file_size_bytes=1, file_path="p",
                       metadata=DocumentMetadata(company_name="Beta PLC", years_covered=[2024])),
    ]
    monkeypatch.setattr(retrieval_step, "plan_multi_doc", broken_plan)
    monkeypatch.setattr(retrieval_step, "decompose_query", fake_decompose)
    monkeypatch.setattr(settings, "MULTIDOC_ENABLED", True)
    monkeypatch.setattr(settings, "MULTIDOC_TOKEN_UNIT", "stored")

    res = await retrieval_step.retrieve_for_scope(svc, "Which unidentified company grew faster?", "nb", docs)
    assert res.routing == "r4"
    assert decomposed_calls == []  # no language model on the route taken because the language model failed
    assert svc.retriever.queries_count == 2  # one search with the question per document
    assert not hasattr(settings, "R4_EMERGENCY_MAX_TOKENS")
    # the first chunk always fits (5000 tokens); the next one would pass MULTIDOC_MAX_TOKENS (8192), as in the measured R4
    assert len(res.retrieved) == 1
