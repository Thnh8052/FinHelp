"""chat_completion transport: one kept-alive HTTP client per event loop, per-request timeouts, a stale connection sent once more, the token budget and
reasoning_effort of a call, and the timing fields of its record. A fake DeepSeek (httpx.MockTransport) stands in for the API: no network."""
import asyncio
import json
import types

import httpx
import pytest

from app.core.config import settings
from app.modules.generation import llm_client

MSG = [{"role": "user", "content": "q"}]
OK = {"choices": [{"finish_reason": "stop", "message": {"content": "ok"}}]}


def sse(*chunks):
    return "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"


@pytest.fixture
def api(monkeypatch):
    """`api.handler(request) -> Response` (default: OK); records `bodies`, the `timeouts` of every request and every client created."""
    state = types.SimpleNamespace(bodies=[], timeouts=[], clients=[], handler=lambda req: httpx.Response(200, json=OK))

    def handle(request):
        state.bodies.append(json.loads(request.content))
        state.timeouts.append(request.extensions["timeout"])
        return state.handler(request)

    real = httpx.AsyncClient

    def make(**kw):
        client = real(transport=httpx.MockTransport(handle), **kw)
        state.clients.append(client)
        return client

    async def no_wait(seconds):
        return None

    monkeypatch.setattr(llm_client.httpx, "AsyncClient", make)
    monkeypatch.setattr(llm_client.asyncio, "sleep", no_wait)
    monkeypatch.setattr(settings, "DEEPSEEK_API_KEY", "k")
    return state


@pytest.fixture
def calls():
    record = []
    token = llm_client.REQUEST_CALLS.set(record)
    yield record
    llm_client.REQUEST_CALLS.reset(token)


# ---------------------------------------------------------------- B1: one client per loop
async def test_two_calls_in_one_loop_use_one_client(api):
    await llm_client.chat_completion(MSG)
    await llm_client.chat_completion(MSG, stream=True)
    assert len(api.clients) == 1 and len(api.bodies) == 2


async def test_close_closes_the_client_and_the_next_call_makes_a_new_one(api):
    await llm_client.chat_completion(MSG)
    await llm_client.close()
    assert api.clients[0].is_closed
    await llm_client.chat_completion(MSG)
    assert len(api.clients) == 2 and not api.clients[1].is_closed


def test_each_event_loop_gets_its_own_client(api):
    async def one():
        return llm_client._client()

    first, second = asyncio.run(one()), asyncio.run(one())
    assert first is not second


async def test_the_client_keeps_connections_alive_longer_than_the_httpx_default(monkeypatch):
    seen = {}
    real = httpx.AsyncClient
    monkeypatch.setattr(llm_client.httpx, "AsyncClient", lambda **kw: seen.update(kw) or real(**kw))
    llm_client._client()
    assert seen["limits"].keepalive_expiry >= 60


@pytest.mark.parametrize("stream", [False, True])
async def test_the_timeout_of_a_call_is_set_per_request_with_connect_write_and_pool_limits(api, stream):
    await llm_client.chat_completion(MSG, timeout=7.0, stream=stream)
    t = api.timeouts[0]
    assert t == {"connect": settings.LLM_CONNECT_TIMEOUT, "read": 7.0, "write": settings.LLM_WRITE_TIMEOUT, "pool": settings.LLM_POOL_TIMEOUT}
    assert (settings.LLM_CONNECT_TIMEOUT, settings.LLM_WRITE_TIMEOUT, settings.LLM_POOL_TIMEOUT) == (5.0, 10.0, 5.0)
    await llm_client.chat_completion(MSG, timeout=2.0, stream=stream)  # the same client, another caller's timeout
    assert api.timeouts[1]["read"] == 2.0


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("error", [httpx.ConnectError("x"), httpx.RemoteProtocolError("closed"), httpx.ReadError("x"), httpx.WriteError("x")])
async def test_a_stale_connection_is_sent_once_more_and_is_not_a_failed_attempt(api, calls, stream, error):
    def handler(req):
        if len(api.bodies) == 1:
            raise error
        return httpx.Response(200, text=sse({"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]})) if stream else httpx.Response(200, json=OK)

    api.handler = handler
    assert await llm_client.chat_completion(MSG, stream=stream) == "ok"
    assert len(api.bodies) == 2 and calls[0]["attempts"] == 1 and calls[0]["status"] == "ok"


async def test_a_stale_connection_is_sent_once_more_only_once(api, calls):
    def handler(req):
        raise httpx.RemoteProtocolError("closed")

    api.handler = handler
    with pytest.raises(llm_client.LLMUnavailableError):
        await llm_client.chat_completion(MSG, retries=1)
    assert len(api.bodies) == 2  # the call and its one repeat: the normal retry loop then decides (here: no retries left)


async def test_a_broken_stream_after_content_was_shown_is_not_sent_again_inside_the_attempt(api, calls):
    class Cut(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield f"data: {json.dumps({'choices': [{'delta': {'content': 'Hi'}}]})}\n\n".encode()
            raise httpx.ReadError("cut")

    def handler(req):
        if len(api.bodies) == 1:
            return httpx.Response(200, stream=Cut())
        return httpx.Response(200, text=sse({"choices": [{"delta": {"content": "Hi there"}, "finish_reason": "stop"}]}))

    api.handler = handler
    pieces = []
    assert await llm_client.chat_completion(MSG, on_delta=pieces.append) == "Hi there"
    assert pieces == ["Hi"]  # the second request is the normal next attempt (nothing passed on again), not a silent repeat of the first
    assert calls[0]["attempts"] == 2


# ---------------------------------------------------------------- B3: budget and reasoning_effort
async def test_a_call_without_thinking_sends_its_own_small_budget(api):
    await llm_client.chat_completion(MSG, max_tokens=60, thinking=False, json_mode=True)
    body = api.bodies[0]
    assert body["max_tokens"] == 60 and body["thinking"] == {"type": "disabled"} and "reasoning_effort" not in body


async def test_a_thinking_call_is_still_raised_to_the_floor(api):
    await llm_client.chat_completion(MSG, max_tokens=60)
    assert api.bodies[0]["max_tokens"] == settings.LLM_MIN_MAX_TOKENS


async def test_the_default_payload_is_what_it_was_before(api):
    await llm_client.chat_completion(MSG, json_mode=True)
    assert api.bodies[0] == {"model": settings.DEFAULT_LLM_MODEL, "temperature": 0.0, "max_tokens": settings.LLM_MIN_MAX_TOKENS, "messages": MSG,
                             "response_format": {"type": "json_object"}}


@pytest.mark.parametrize("effort", ["low", "high", "max"])
async def test_a_reasoning_effort_is_sent_with_thinking_on(api, effort):
    await llm_client.chat_completion(MSG, reasoning_effort=effort)
    body = api.bodies[0]
    assert body["reasoning_effort"] == effort and "thinking" not in body and body["max_tokens"] == settings.LLM_MIN_MAX_TOKENS


async def test_effort_none_is_thinking_off(api):
    await llm_client.chat_completion(MSG, max_tokens=60, reasoning_effort="none")
    await llm_client.chat_completion(MSG, max_tokens=60, thinking=False)
    assert api.bodies[0] == api.bodies[1] and "reasoning_effort" not in api.bodies[0] and api.bodies[0]["max_tokens"] == 60


@pytest.mark.parametrize("effort", ["medium", "", "LOW", 3])
async def test_an_unknown_effort_is_refused_before_any_request(api, effort):
    with pytest.raises(ValueError):
        await llm_client.chat_completion(MSG, reasoning_effort=effort)
    assert api.bodies == []


@pytest.mark.parametrize("effort", ["low", "high", "max"])
async def test_an_effort_with_thinking_off_is_a_contradiction(api, effort):
    with pytest.raises(ValueError):
        await llm_client.chat_completion(MSG, thinking=False, reasoning_effort=effort)
    assert api.bodies == []


# ---------------------------------------------------------------- A1: timing fields of the call record
def reasoning_then_content(req):
    return httpx.Response(200, text=sse(
        {"choices": [{"delta": {"role": "assistant"}}]},
        {"choices": [{"delta": {"reasoning_content": ""}}]},
        {"choices": [{"delta": {"reasoning_content": "hmm"}}]},
        {"choices": [{"delta": {"content": "Answer"}}]},
        {"choices": [{"delta": {}, "finish_reason": "stop"}]}))


async def test_a_streamed_call_records_first_event_then_first_thinking_then_first_piece(api, calls):
    api.handler = reasoning_then_content
    await llm_client.chat_completion(MSG, stream=True, reasoning_effort="high")
    rec = calls[0]
    assert None not in (rec["first_event_seconds"], rec["first_thinking_seconds"], rec["first_piece_seconds"])
    assert rec["first_event_seconds"] <= rec["first_thinking_seconds"] <= rec["first_piece_seconds"] <= rec["seconds"]
    assert rec["finish_reason"] == "stop" and rec["reasoning_effort"] == "high"


async def test_a_call_without_reasoning_has_no_first_thinking(api, calls):
    api.handler = lambda req: httpx.Response(200, text=sse({"choices": [{"delta": {"content": "A"}, "finish_reason": "stop"}]}))
    await llm_client.chat_completion(MSG, stream=True, thinking=False)
    rec = calls[0]
    assert rec["first_thinking_seconds"] is None and rec["first_event_seconds"] is not None and rec["reasoning_effort"] is None


async def test_a_call_that_is_not_streamed_has_no_first_event_and_records_its_finish_reason(api, calls):
    await llm_client.chat_completion(MSG)
    rec = calls[0]
    assert rec["first_event_seconds"] is None and rec["first_thinking_seconds"] is None and rec["finish_reason"] == "stop"


async def test_a_failed_call_has_no_finish_reason_and_a_retried_one_keeps_the_last(api, calls):
    api.handler = lambda req: httpx.Response(500)
    with pytest.raises(llm_client.LLMUnavailableError):
        await llm_client.chat_completion(MSG, retries=2)
    assert calls[0]["finish_reason"] is None
    replies = [{"choices": [{"finish_reason": "length", "message": {"content": ""}}]}, OK]
    api.handler = lambda req: httpx.Response(200, json=replies.pop(0))
    await llm_client.chat_completion(MSG)
    assert calls[1]["attempts"] == 2 and calls[1]["finish_reason"] == "stop"


async def test_effort_none_is_recorded_as_not_sent(api, calls):
    await llm_client.chat_completion(MSG, reasoning_effort="none")
    assert calls[0]["reasoning_effort"] is None and calls[0]["thinking"] is False
