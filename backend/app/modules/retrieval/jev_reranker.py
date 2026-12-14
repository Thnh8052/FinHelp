"""Jev (TypeSafe decision model) reranker in shared-context mode.

Each query's passages are scored together in one POST /v1/systemone state (one yes/no "noul" question per passage;
groups exceeding JEV_GROUP_TOKENS are split). Keeps one httpx.AsyncClient per running event loop for TLS reuse.
Any failure raises RuntimeError (or falls back to Qwen3 when RERANK_QWEN_FALLBACK is on and Qwen is reachable) so
every caller in hybrid_search degrades cleanly to the first-stage order rather than failing the question.
"""
import asyncio
import functools
import math
import weakref
from typing import Any, Callable, Dict, List, Sequence, Tuple

import httpx

from app.core.config import settings
from app.core.logging import logger
from app.modules.retrieval.reranker import QwenRerankerService

SHARED_QUESTION = (
    "The query is a search for information in a company's financial report. Does passage {pid} contain information needed to answer "
    "the query, such as the relevant financial statement line items and figures or the relevant narrative disclosure?"
)
_RETRY_STATUSES = frozenset({408, 429, 529, *range(500, 600)})
_MAX_ATTEMPTS = 3
_clients: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, httpx.AsyncClient]" = weakref.WeakKeyDictionary()


@functools.lru_cache(maxsize=1)
def _cl100k():
    import tiktoken

    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    try:
        return len(_cl100k().encode(text, disallowed_special=()))
    except Exception:
        return len(text) // 3 + 1


def _client() -> httpx.AsyncClient:
    loop = asyncio.get_running_loop()
    client = _clients.get(loop)
    if client is None or client.is_closed:
        client = _clients[loop] = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.JEV_TIMEOUT_SECONDS, connect=5.0),
            limits=httpx.Limits(keepalive_expiry=60.0),
        )
    return client


async def close() -> None:
    """Close the client of the running loop (application shutdown)."""
    client = _clients.pop(asyncio.get_running_loop(), None)
    if client is not None:
        await client.aclose()


def _retry_delay(resp: httpx.Response, default: float) -> float:
    ra_ms = resp.headers.get("retry-after-ms")
    ra_s = resp.headers.get("retry-after")
    raw = ra_ms or ra_s
    if raw:
        try:
            return max(0.0, min(float(raw) / (1000.0 if ra_ms else 1.0), 4.0))
        except ValueError:
            pass
    return default


async def _post_systemone(body: Dict[str, Any]) -> Dict[str, Any]:
    api_key = settings.JEV_API_KEY
    if not api_key:
        raise RuntimeError("Jev reranker unavailable: JEV_API_KEY is not set")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    url = settings.JEV_BASE_URL
    delay = 0.5
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        last = attempt == _MAX_ATTEMPTS
        try:
            resp = await _client().post(url, json=body, headers=headers)
        except httpx.TransportError as exc:
            if last:
                raise RuntimeError(f"Jev reranker unavailable: {type(exc).__name__}") from exc
        else:
            if resp.status_code not in _RETRY_STATUSES or last:
                if resp.status_code >= 400:
                    raise RuntimeError(f"Jev reranker unavailable: HTTP {resp.status_code}")
                try:
                    return resp.json()
                except ValueError as exc:
                    raise RuntimeError("Jev reranker unavailable: invalid JSON") from exc
            delay = _retry_delay(resp, delay)
        await asyncio.sleep(delay)
        delay = min(delay * 2.0, 4.0)
    raise RuntimeError("Jev reranker unavailable")


def _build_groups(
    pairs: Sequence[Tuple[str, str]],
    group_tokens: int,
    token_counter: Callable[[str], int] = count_tokens,
) -> List[Tuple[str, List[str]]]:
    by_q: Dict[str, List[str]] = {}
    for q, p in pairs:
        by_q.setdefault(q, []).append(p)
    groups: List[Tuple[str, List[str]]] = []
    for q, ps in by_q.items():
        cur: List[str] = []
        size = 0
        for p in ps:
            t = token_counter(p)
            if cur and size + t > group_tokens:
                groups.append((q, cur))
                cur, size = [], 0
            cur.append(p)
            size += t
        groups.append((q, cur))
    return groups


class JevRerankerService:
    """Shared-context Jev reranker (07_decision_rerank: +8 net on Gold v2, +5.3 pts compl@6 on FB150 R3, ~0.4 s/q)."""

    uses_windows = False       # whole chunks match windowed on Gold v2 (177/187) with -39% pairs and ~20% fewer tokens
    fuse_single_doc = False    # pure Jev order (R3) beats RRF fusion (R3f) on FB150 (R@4 +8/-0, p=0.0078)
    supports_prescore = False  # shared-context scoring needs the full single-doc pool in one call (~0.25 s)

    def __init__(self, poster: Callable[[Dict[str, Any]], Any] = _post_systemone, token_counter: Callable[[str], int] = count_tokens):
        self._poster = poster
        self._count_tokens = token_counter

    async def _score_group(self, query: str, passages: List[str], lim: asyncio.Semaphore) -> List[Tuple[str, str, float]]:
        ids = [f"p{i + 1}" for i in range(len(passages))]
        body = {
            "model": settings.JEV_MODEL,
            "state": {"query": query, "passages": [{"id": pid, "text": p} for pid, p in zip(ids, passages)]},
            "questions": {pid: {"type": "noul", "instructions": SHARED_QUESTION.format(pid=pid)} for pid in ids},
        }
        async with lim:
            data = await self._poster(body)
        try:
            answers = data["answers"]
            out: List[Tuple[str, str, float]] = []
            for pid, p in zip(ids, passages):
                val = float(answers[pid]["noul"])
                if not math.isfinite(val):
                    raise ValueError("non-finite score")
                out.append((query, p, val))
            return out
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError(f"Jev reranker unavailable: malformed response ({type(exc).__name__})") from exc

    async def _score_pairs_jev(self, pairs: Sequence[Tuple[str, str]]) -> List[float]:
        uniq = list(dict.fromkeys(pairs))
        groups = _build_groups(uniq, settings.JEV_GROUP_TOKENS, self._count_tokens)
        lim = asyncio.Semaphore(max(1, settings.JEV_CONCURRENCY))
        nested = await asyncio.gather(*(self._score_group(q, ps, lim) for q, ps in groups))
        by_pair = {(q, p): s for group in nested for q, p, s in group}
        return [by_pair[pair] for pair in pairs]

    async def score_pairs(self, pairs: Sequence[Tuple[str, str]]) -> List[float]:
        if not pairs:
            return []
        try:
            return await self._score_pairs_jev(pairs)
        except RuntimeError as exc:
            if settings.RERANK_QWEN_FALLBACK and (settings.REMOTE_GPU_URL or QwenRerankerService.is_loaded()):
                logger.warning(f"Jev reranker failed, falling back to Qwen: {str(exc)[:120]}")
                return await QwenRerankerService().score_pairs(pairs)
            raise

    async def score(self, question: str, passages: List[str]) -> List[float]:
        if not passages:
            return []
        return await self.score_pairs([(question, p) for p in passages])
