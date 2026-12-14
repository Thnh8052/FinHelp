"""Unit tests for JevRerankerService and its integration in HybridSearchService & warmup (no network, no GPU)."""
import types

import httpx
import pytest

from app.core.config import settings
from app.modules.query_router.planner import PlanItem
from app.modules.retrieval import jev_reranker
from app.modules.retrieval.hybrid_search import HybridSearchService
from app.modules.retrieval.jev_reranker import JevRerankerService
from app.modules.retrieval.reranker import QwenRerankerService, create_reranker, use_jev
from app.modules.retrieval.term_cache import TERMS
from tests.test_tk49_selection import _TypedChunks


class _FakePoster:
    """Records every request body and returns each passage's score embedded as `s=<float>`."""

    def __init__(self, fail_with=None):
        self.bodies = []
        self.fail_with = fail_with

    async def __call__(self, body):
        self.bodies.append(body)
        if self.fail_with is not None:
            raise self.fail_with
        texts = {p["id"]: p["text"] for p in body["state"]["passages"]}
        return {
            "answers": {pid: {"type": "noul", "noul": float(texts[pid].split("s=")[1].split()[0])} for pid in body["questions"]},
            "usage": {"input_tokens": 42},
        }


@pytest.mark.parametrize(
    "backend, key, expected_jev",
    [
        ("auto", "jev-key", True),
        ("auto", None, False),
        ("auto", "", False),
        ("jev", "jev-key", True),
        ("jev", None, True),
        ("qwen", "jev-key", False),
    ],
)
def test_reranker_selection(monkeypatch, backend, key, expected_jev):
    monkeypatch.setattr(settings, "RERANKER_BACKEND", backend)
    monkeypatch.setattr(settings, "JEV_API_KEY", key)
    assert use_jev() is expected_jev
    assert isinstance(create_reranker(), JevRerankerService if expected_jev else QwenRerankerService)


async def test_shared_grouping_dedup_order_and_token_splitting(monkeypatch):
    monkeypatch.setattr(settings, "JEV_GROUP_TOKENS", 12)
    poster = _FakePoster()
    rr = JevRerankerService(poster=poster, token_counter=lambda t: 5)
    pairs = [("q1", "a s=0.9"), ("q1", "b s=0.2"), ("q1", "c s=0.7"), ("q2", "d s=0.5"), ("q1", "a s=0.9")]
    scores = await rr.score_pairs(pairs)
    assert scores == [0.9, 0.2, 0.7, 0.5, 0.9]
    # q1 has 3 unique passages x 5 tokens > 12 -> split [2, 1]; q2 has [1]
    assert sorted(len(b["state"]["passages"]) for b in poster.bodies) == [1, 1, 2]
    assert all(b["model"] == settings.JEV_MODEL for b in poster.bodies)
    assert all(q["type"] == "noul" for b in poster.bodies for q in b["questions"].values())


async def test_post_systemone_retries_transient_errors_and_hides_key(monkeypatch):
    monkeypatch.setattr(settings, "JEV_API_KEY", "super-secret-jev-key")
    monkeypatch.setattr(jev_reranker.asyncio, "sleep", lambda _d: _noop())
    calls = []

    async def fake_post(self, url, json, headers):
        calls.append((url, headers["Authorization"]))
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after-ms": "10"}, request=httpx.Request("POST", url))
        return httpx.Response(200, json={"answers": {"p1": {"noul": 0.88}}}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    got = await jev_reranker._post_systemone({"state": {}, "questions": {}})
    assert got == {"answers": {"p1": {"noul": 0.88}}} and len(calls) == 2 and calls[0][1] == "Bearer super-secret-jev-key"


async def test_post_systemone_401_fails_immediately_without_leaking_key(monkeypatch):
    monkeypatch.setattr(settings, "JEV_API_KEY", "super-secret-jev-key")
    calls = []

    async def fake_post(self, url, json, headers):
        calls.append(url)
        return httpx.Response(401, text="Unauthorized", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    with pytest.raises(RuntimeError, match="HTTP 401") as err:
        await jev_reranker._post_systemone({"state": {}, "questions": {}})
    assert len(calls) == 1 and "super-secret-jev-key" not in str(err.value)


async def test_jev_failure_falls_back_to_qwen_only_when_reachable(monkeypatch):
    rr = JevRerankerService(poster=_FakePoster(fail_with=RuntimeError("Jev reranker unavailable: HTTP 503")))
    qwen_calls = []

    async def fake_qwen(self, pairs):
        qwen_calls.append(list(pairs))
        return [0.42] * len(pairs)

    monkeypatch.setattr(QwenRerankerService, "score_pairs", fake_qwen)
    monkeypatch.setattr(QwenRerankerService, "_model", None)
    monkeypatch.setattr(settings, "RERANK_QWEN_FALLBACK", True)

    # No remote worker and Qwen not loaded -> must NOT cold-load local Qwen; raises so hybrid_search degrades to first-stage
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", None)
    with pytest.raises(RuntimeError, match="HTTP 503"):
        await rr.score_pairs([("q", "p")])
    assert qwen_calls == []

    # With remote GPU worker configured -> falls back cleanly to Qwen
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", "https://gpu.example")
    assert await rr.score_pairs([("q", "p")]) == [0.42]
    assert qwen_calls == [[("q", "p")]]


async def test_jev_skips_windows_in_multidoc_even_when_setting_is_true(monkeypatch):
    from tests.test_multidoc import _FakeEmbedder, _PlannedRetriever

    long_text = " ".join(["filler"] * 300 + ["s=0.95"] + ["filler"] * 100)
    by_document = {"d1": [("long", 0.9), ("short", 0.8)]}
    text = {"long": long_text, "short": "short text s=0.1"}
    poster = _FakePoster()

    monkeypatch.setattr(settings, "RERANK_ENABLED", True)
    monkeypatch.setattr(settings, "RERANK_WINDOWS_ENABLED", True)
    monkeypatch.setattr(settings, "MULTIDOC_QUESTION_LANE_PER_DOC", False)
    TERMS.clear()

    svc = HybridSearchService.__new__(HybridSearchService)
    svc.embedder = _FakeEmbedder()
    svc.retriever = _PlannedRetriever(by_document)
    svc.chunk_repo = _TypedChunks(text, by_document, {}, {"long": 700, "short": 50})
    svc.reranker = JevRerankerService(poster=poster)
    svc._qwen = {}

    chunks = await svc.retrieve_planned("headcount?", [PlanItem("employees", ["d1"])], "nb", ["d1"])
    sent_texts = [p["text"] for b in poster.bodies for p in b["state"]["passages"]]
    assert long_text in sent_texts
    assert all(t in (long_text, text["short"]) for t in sent_texts)  # zero 200-word windows scored
    assert chunks[0]["chunk_id"] == "long"


async def test_single_doc_with_jev_uses_pure_jev_order_and_skips_prescore(monkeypatch):
    # First-stage order has 11 chunks: c0..c10. c10 gets Jev score 0.95, c0 gets 0.80.
    # Under RRF fusion (R3f): c0 = 1/60 + 1/61 = 0.03306 > c10 = 1/70 + 1/60 = 0.03095 (c0 wins).
    # Under pure Jev order (R3): c10 (0.95) beats c0 (0.80).
    ids = [f"c{i}" for i in range(11)]
    text = {cid: f"chunk {cid} s={0.95 if cid == 'c10' else (0.80 if cid == 'c0' else 0.10)}" for cid in ids}
    embed_calls = []

    class _Emb:
        async def embed_queries(self, qs):
            embed_calls.append(list(qs))
            return [[0.0] for _ in qs]

    class _Ret:
        async def search_vectors(self, vecs, nb, doc, limit):
            return [[{"chunk_id": cid, "score": 1.0 - i * 0.01} for i, cid in enumerate(ids)] for _ in vecs]

    class _Chunks:
        async def get_chunks_by_ids(self, cids):
            return [types.SimpleNamespace(chunk_id=cid, document_id="d1", page=1, section=None, chunk_type="text", content=text[cid], token_count=100) for cid in cids]

    poster = _FakePoster()
    monkeypatch.setattr(settings, "RERANK_ENABLED", True)
    monkeypatch.setattr(settings, "RETRIEVAL_POOL_SIZE", 20)
    monkeypatch.setattr(settings, "RETRIEVAL_TOP_K", 6)

    svc = HybridSearchService.__new__(HybridSearchService)
    svc.embedder, svc.retriever, svc.chunk_repo = _Emb(), _Ret(), _Chunks()
    svc.reranker = JevRerankerService(poster=poster)
    svc._qwen = {}

    # prescore must no-op for Jev (no embed, no API call)
    await svc.prescore("What was revenue?", "nb", "d1")
    assert embed_calls == [] and poster.bodies == []

    # retrieve_research sends all 11 chunks in one shared request and orders purely by Jev (R3)
    got = await svc.retrieve_research("What was revenue?", ["revenue"], "nb", "d1")
    assert len(poster.bodies) == 1 and len(poster.bodies[0]["state"]["passages"]) == 11
    assert [c["chunk_id"] for c in got[:2]] == ["c10", "c0"]


async def test_warmup_skips_qwen_when_jev_is_active(monkeypatch):
    from app.modules.retrieval import warmup

    called = {"embed": 0, "qwen": 0}

    async def fake_embed(self, qs):
        called["embed"] += 1
        return [[0.0]]

    async def fake_qwen(self, pairs):
        called["qwen"] += 1
        return [0.5]

    monkeypatch.setattr(settings, "PRELOAD_MODELS", True)
    monkeypatch.setattr(settings, "RERANK_ENABLED", True)
    monkeypatch.setattr(settings, "RERANKER_BACKEND", "auto")
    monkeypatch.setattr(settings, "JEV_API_KEY", "jev-key")
    monkeypatch.setattr(warmup.DenseEmbeddingService, "embed_queries", fake_embed)
    monkeypatch.setattr(warmup.QwenRerankerService, "score_pairs", fake_qwen)

    await warmup.warm_models()
    assert called == {"embed": 1, "qwen": 0}


async def _noop():
    return None
