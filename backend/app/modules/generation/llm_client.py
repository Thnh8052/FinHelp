import asyncio
import json
import time
import weakref
from collections import Counter
from contextvars import ContextVar
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple, TypeVar, Union

import httpx

from app.core.config import settings
from app.core.error_codes import Code
from app.core.exceptions import DomainException
from app.core.logging import logger

RETRYABLE_STATUS = {408, 409, 425, 429}
REASONING_EFFORTS = (None, "none", "low", "high", "max")
# One client per event loop, kept alive: a new one per call set up a new TLS connection to the API for each of the 3-5 calls of a question (same fix as retrieval/gpu_client.py).
_clients: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, httpx.AsyncClient]" = weakref.WeakKeyDictionary()
# A kept-alive connection the server closed while idle fails on first use; these errors before any byte of the reply mean the call was never answered, so it is sent once more on a fresh one.
_BROKEN_CONNECTION = (httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadError, httpx.WriteError)
# Token counts of every successful reply in this process (the API's `usage`, retried cut replies included): calls,
# prompt_tokens, completion_tokens, prompt_cache_hit_tokens, prompt_cache_miss_tokens. Read by the evaluation scripts for cost.
USAGE: Counter = Counter()
# The same counts for the request being served (set by the orchestrator, None elsewhere): calls and tokens go into its trace.
REQUEST_USAGE: ContextVar = ContextVar("request_usage", default=None)
# One record per call of the request being served (set by the orchestrator, None elsewhere; goes into its trace as llm_calls): what the call was for (`purpose`),
# seconds with retries, seconds to the first piece of a streamed one, attempts, how it ended, tokens. REQUEST_USAGE keeps only the sum.
T = TypeVar("T")
REQUEST_CALLS: ContextVar = ContextVar("request_calls", default=None)
_CALL: ContextVar = ContextVar("llm_call", default=None)  # the token counts of the call being made, to put in its record
TOKEN_KEYS = ("prompt_tokens", "completion_tokens", "reasoning_tokens", "prompt_cache_hit_tokens", "prompt_cache_miss_tokens")


class LLMUnavailableError(DomainException):
    """The language-model service has no key, rejected the call, or stayed unreachable after retries."""


class LLMTruncatedError(LLMUnavailableError):
    """The reply was still cut by the token budget at its ceiling: the model reasoned or wrote past every budget it was given. Not an outage, but the call has no usable
    result, so it is an error for every caller that already handles an unreachable model (an empty text used to be returned, and an answer turned it into "not found")."""


def _client() -> httpx.AsyncClient:
    loop = asyncio.get_running_loop()
    client = _clients.get(loop)
    if client is None or client.is_closed:
        # keepalive_expiry: the default 5 s is shorter than the gap between two calls of a question (retrieval and the planner run in between). The timeout is set per request (it differs by caller).
        client = _clients[loop] = httpx.AsyncClient(limits=httpx.Limits(keepalive_expiry=60.0))
    return client


async def close() -> None:
    """Close the client of the running loop (application shutdown)."""
    client = _clients.pop(asyncio.get_running_loop(), None)
    if client is not None:
        await client.aclose()


def _record_usage(usage: Optional[Dict]) -> None:
    counts = {k: v for k, v in (usage or {}).items() if isinstance(v, int)} | {"calls": 1}
    reasoning = ((usage or {}).get("completion_tokens_details") or {}).get("reasoning_tokens")  # the API nests it; it is already inside completion_tokens
    if isinstance(reasoning, int):
        counts["reasoning_tokens"] = reasoning
    USAGE.update(counts)
    if REQUEST_USAGE.get() is not None:
        REQUEST_USAGE.get().update(counts)
    if _CALL.get() is not None:
        _CALL.get().update(counts)


def _drop(piece: str) -> None:
    """The listener of a stream that nobody shows piece by piece."""


FINISHED = (None, "", "stop", "tool_calls")  # the finish reasons of a whole reply ("length" is handled apart: a larger budget)


async def _streamed(client: httpx.AsyncClient, url: str, headers: Dict, payload: Dict, on_delta: Callable[[str], None],
                    on_thinking: Optional[Callable[[], None]] = None, timeout: Optional[httpx.Timeout] = None,
                    note: Optional[Dict] = None) -> Tuple[int, str, Optional[str]]:
    """(status, content, finish_reason) of a streamed call; every piece of content goes to `on_delta` as it arrives. The reasoning
    of a thinking model (reasoning_content) is not passed on, only that it started: `on_thinking` is called once, at its first piece.
    `note` (the call's record) gets `replied` once the headers arrived (after that a broken connection is no stale one) and the times of the first event and first reasoning piece."""
    note = {} if note is None else note
    parts: List[str] = []
    tool_calls: Dict[int, Dict[str, Any]] = {}  # function calling: each call arrives in pieces, its arguments split across them
    thinking_told = False
    finish: Optional[str] = None
    async with client.stream("POST", url, headers=headers, json={**payload, "stream": True, "stream_options": {"include_usage": True}},
                             timeout=timeout) as resp:
        note["replied"] = True
        if resp.status_code != 200:
            await resp.aread()
            return resp.status_code, "", None
        async for line in resp.aiter_lines():
            if not line.startswith("data:"):
                continue
            note.setdefault("first_event", time.perf_counter())
            data = line[5:].strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            if chunk.get("usage"):
                _record_usage(chunk["usage"])
            for choice in chunk.get("choices") or []:
                if not thinking_told and (choice.get("delta") or {}).get("reasoning_content"):
                    thinking_told = True
                    note.setdefault("first_thinking", time.perf_counter())
                    if on_thinking:
                        on_thinking()
                piece = (choice.get("delta") or {}).get("content")
                if piece:
                    parts.append(piece)
                    on_delta(piece)
                for tc in (choice.get("delta") or {}).get("tool_calls") or []:
                    call = tool_calls.setdefault(tc.get("index", 0), {"id": None, "type": "function", "function": {"name": "", "arguments": ""}})
                    call["id"] = tc.get("id") or call["id"]
                    call["function"]["name"] += (tc.get("function") or {}).get("name") or ""
                    call["function"]["arguments"] += (tc.get("function") or {}).get("arguments") or ""
                finish = choice.get("finish_reason") or finish
    note["tool_calls"] = [tool_calls[i] for i in sorted(tool_calls)]
    return 200, "".join(parts).strip(), finish


async def chat_completion(
    messages: List[Dict[str, str]],
    *,
    max_tokens: int = 1200,
    json_mode: bool = False,
    timeout: float = 80.0,
    retries: int = 4,
    on_delta: Optional[Callable[[str], None]] = None,
    thinking: bool = True,
    stream: bool = False,
    purpose: str = "",
    on_thinking: Optional[Callable[[], None]] = None,
    reasoning_effort: Optional[str] = None,
    tools: Optional[List[Dict[str, Any]]] = None,
    tool_choice: Optional[str] = None,
) -> Union[str, Dict[str, Any]]:
    """What the call is for (`purpose`: guard, plan, answer...) and how long it took go into the request's llm_calls (REQUEST_CALLS).
    Call the DeepSeek chat-completions API (temperature 0) with timeout and exponential backoff.
    `max_tokens` is raised to LLM_MIN_MAX_TOKENS: the reasoning of deepseek-flash counts against it, and a small budget made the
    planner come back empty on ambiguous questions (finish_reason 'length', no content). A cut reply is retried with twice the budget.
    A call with `thinking=False` has no reasoning to pay for: it sends its own `max_tokens` as is (the guard's 60).
    `reasoning_effort`: None sends nothing (the API's default); "none" is `thinking=False`; "low" / "high" / "max" go to the API with thinking on (with `thinking=False` they contradict: ValueError).
    With `on_delta` the first attempt's pieces are passed to it as they arrive; a retry is not passed on (the caller receives the whole text
    as the return value and shows that).
    `stream=True` (or an `on_delta`) receives EVERY attempt as a stream even with no one listening. Needed for a call that may write for a long time: measured
    14/11, a non-streamed generation sends no byte until it ends (a 39 s one: headers at 0.5 s, the whole body at 39.0 s), so the read timeout then limits the whole
    generation (80 s is about 17,000 tokens) and a longer answer would time out, be asked again the same way, and fail. A stream sends bytes all along: the timeout
    only counts silence.
    `tools` (function calling, the answer's `calculate` tool): the call returns the whole message, {"content": str, "tool_calls": list}, streamed or not;
    `tool_choice` ("required" on the first round of answer mode "tool") goes with it."""
    if reasoning_effort not in REASONING_EFFORTS:
        raise ValueError(f"reasoning_effort must be one of {REASONING_EFFORTS}, not {reasoning_effort!r}")
    if reasoning_effort == "none":
        thinking = False
    elif reasoning_effort and not thinking:
        raise ValueError(f"reasoning_effort={reasoning_effort!r} contradicts thinking=False")
    sent_effort = None if reasoning_effort == "none" else reasoning_effort  # "none" is sent as thinking disabled, not as an effort
    started = time.perf_counter()
    note: Dict = {"attempts": 0, "status": "failed", "first": None, "finish": None}
    listener = on_delta
    if REQUEST_CALLS.get() is not None and (on_delta is not None or stream):  # a streamed call: when its first piece arrived, the listener still gets every piece
        def on_delta(piece: str) -> None:
            if note["first"] is None:
                note["first"] = time.perf_counter()
            (listener or _drop)(piece)
    counts: Counter = Counter()
    token = _CALL.set(counts)
    try:
        return await _complete(messages, max_tokens, json_mode, timeout, retries, on_delta, thinking, stream, note, on_thinking, sent_effort, tools, tool_choice)
    except asyncio.CancelledError:  # the guard gives up on a slow call
        note["status"] = "cancelled"
        raise
    finally:
        _CALL.reset(token)
        record = REQUEST_CALLS.get()
        if record is not None:
            record.append({"purpose": purpose, "seconds": round(time.perf_counter() - started, 2), "attempts": note["attempts"], "status": note["status"],
                           "first_piece_seconds": None if note["first"] is None else round(note["first"] - started, 2), "thinking": thinking,
                           # first_event / first_thinking: the first attempt that had one (a retry does not overwrite it); finish_reason: the last attempt's
                           "first_event_seconds": _since(note, "first_event", started), "first_thinking_seconds": _since(note, "first_thinking", started),
                           "finish_reason": note["finish"], "reasoning_effort": sent_effort,
                           **{k: counts.get(k, 0) for k in TOKEN_KEYS}})


async def with_deadline(call: Awaitable[T], seconds: float) -> T:
    """asyncio.wait_for, and a model call it stopped is recorded as "timeout": a call the orchestrator stops because another step already answered
    stays "cancelled", which the admin pages do not count as failed (demo check 10/12: every cancelled call stored had been stopped on purpose)."""
    record = REQUEST_CALLS.get()
    start = len(record) if record is not None else 0
    try:
        return await asyncio.wait_for(call, seconds)
    except asyncio.TimeoutError:
        for r in (record or [])[start:]:
            if r.get("status") == "cancelled":
                r["status"] = "timeout"
        raise


def _since(note: Dict, key: str, started: float) -> Optional[float]:
    return None if key not in note else round(note[key] - started, 2)


async def _complete(messages: List[Dict[str, str]], max_tokens: int, json_mode: bool, timeout: float, retries: int, on_delta: Optional[Callable[[str], None]],
                    thinking: bool, stream: bool, note: Dict, on_thinking: Optional[Callable[[], None]] = None,
                    reasoning_effort: Optional[str] = None, tools: Optional[List[Dict[str, Any]]] = None,
                    tool_choice: Optional[str] = None) -> Union[str, Dict[str, Any]]:
    if not settings.DEEPSEEK_API_KEY:
        raise LLMUnavailableError(Code.LLM_NOT_CONFIGURED)

    payload: Dict = {
        "model": settings.DEFAULT_LLM_MODEL,
        "temperature": 0.0,
        "max_tokens": max(max_tokens, settings.LLM_MIN_MAX_TOKENS) if thinking else max_tokens,  # without thinking there is no reasoning to pay for
        "messages": messages,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    if not thinking:  # a short classification: no reasoning (DeepSeek: temperature 0 then holds, replies are repeatable)
        payload["thinking"] = {"type": "disabled"}
    if reasoning_effort:
        payload["reasoning_effort"] = reasoning_effort
    if tools:
        payload["tools"] = tools
        if tool_choice:
            payload["tool_choice"] = tool_choice
    headers = {"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}", "Content-Type": "application/json"}

    url = f"{settings.LLM_BASE_URL}/chat/completions"
    delay = 2.0
    streaming = stream or on_delta is not None
    request_timeout = httpx.Timeout(timeout, connect=settings.LLM_CONNECT_TIMEOUT, write=settings.LLM_WRITE_TIMEOUT, pool=settings.LLM_POOL_TIMEOUT)
    for attempt in range(1, retries + 1):
        note["attempts"] = attempt
        note["finish"] = None
        sink, on_delta = on_delta, None  # pieces go to the listener for the first attempt only: those of a second one would repeat the first
        told, on_thinking = on_thinking, None  # so does the news that the model started thinking
        try:
            for fresh in (False, True):  # a second go inside the attempt only for a stale connection (below)
                note["replied"] = False
                try:
                    client = _client()
                    if streaming:
                        status, content, finish = await _streamed(client, url, headers, payload, sink or _drop, **({"on_thinking": told} if told else {}),
                                                                  timeout=request_timeout, note=note)
                        if tools:
                            content = {"content": content, "tool_calls": note.get("tool_calls") or []}
                    else:
                        resp = await client.post(url, headers=headers, json=payload, timeout=request_timeout)
                        status, content, finish = resp.status_code, "", None
                        if status == 200:
                            body = resp.json()
                            _record_usage(body.get("usage"))
                            choice = body["choices"][0]
                            content, finish = (choice["message"].get("content") or "").strip(), choice.get("finish_reason")
                            if tools:
                                content = {"content": content, "tool_calls": choice["message"].get("tool_calls") or []}
                    break
                except _BROKEN_CONNECTION as exc:
                    if fresh or note["replied"]:  # once only, and never after the reply began (pieces may already be on screen)
                        raise
                    logger.info(f"LLM call: stale connection ({type(exc).__name__}), sent again on a new one")
            note["finish"] = finish
            if status == 200:
                if finish == "length":
                    if payload["max_tokens"] < settings.LLM_MAX_TOKENS_CEILING:
                        logger.warning(f"LLM reply cut at max_tokens={payload['max_tokens']}; retrying with a larger budget")
                        payload["max_tokens"] = min(payload["max_tokens"] * 2, settings.LLM_MAX_TOKENS_CEILING)
                        continue
                    logger.warning(f"LLM reply still cut at max_tokens={payload['max_tokens']}, the ceiling: no usable result")
                    note["status"] = "truncated"
                    raise LLMTruncatedError(Code.LLM_UNAVAILABLE)  # not the empty or half text: no caller may take it for an answer
                if finish in FINISHED:
                    note["status"] = "ok"
                    return content
                # the provider stopped the reply ("insufficient_system_resource", "aborted", "content_filter"): half an answer, asked again like a failed call (R7)
                logger.warning(f"LLM call attempt {attempt}/{retries}: reply interrupted ({finish})")
            elif status < 500 and status not in RETRYABLE_STATUS:
                # Auth / bad-request errors do not heal by retrying.
                note["status"] = "rejected"
                raise LLMUnavailableError(Code.LLM_REJECTED, status=status)
            else:
                logger.warning(f"LLM call attempt {attempt}/{retries}: HTTP {status}")
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            logger.warning(f"LLM call attempt {attempt}/{retries} failed: {type(exc).__name__}")
        if attempt < retries:
            await asyncio.sleep(delay)
            delay = min(delay * 1.6, 20.0)
    raise LLMUnavailableError(Code.LLM_UNAVAILABLE)
