"""Sliding-window limits for the endpoints that guess secrets (login, one-time codes) and for what guests may spend.
In memory: one limit per server process, reset on restart. ponytail: several uvicorn workers would each count on their own; move this to a shared store then."""
import ipaddress
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import Request

from app.core.config import settings
from app.core.error_codes import Code, api_error

DAY_SECONDS = 24 * 60 * 60
MAX_TRACKED_KEYS = 10_000


class RateLimiter:
    def __init__(self) -> None:
        self._events: Dict[str, Deque[float]] = defaultdict(deque)
        self._last_gc: float = 0.0

    def _prune_stale(self, now: float) -> None:
        if len(self._events) <= MAX_TRACKED_KEYS or now - self._last_gc < 60:
            return
        self._last_gc = now
        stale = [k for k, ev in self._events.items() if not ev or now - ev[-1] > DAY_SECONDS]
        for k in stale:
            self._events.pop(k, None)

    def _recent(self, key: str, window: float) -> Deque[float]:
        events, now = self._events[key], time.monotonic()
        while events and now - events[0] > window:
            events.popleft()
        if not events:
            self._events.pop(key, None)  # idle keys do not pile up
        return events

    def record(self, key: str) -> None:
        now = time.monotonic()
        self._prune_stale(now)
        self._events[key].append(now)

    def blocked(self, key: str, limit: int, window: float) -> bool:
        return len(self._recent(key, window)) >= limit

    def forget_latest(self, key: str) -> None:
        """Take back the last event of `key`: it turned out not to count."""
        events = self._events.get(key)
        if events:
            events.pop()

    def clear(self, key: str) -> None:
        self._events.pop(key, None)

    def reset(self) -> None:
        self._events.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    host = request.client.host if request.client else "unknown"
    trusted = settings.TRUSTED_PROXY_IPS
    if not trusted or host not in trusted:
        return host
    headers = getattr(request, "headers", None) or {}
    forwarded = headers.get("x-forwarded-for") or headers.get("x-real-ip") or ""
    # Each proxy adds the address it saw at the end, so the last one that is not a proxy of ours is the visitor; what stands before it was sent by the visitor
    for candidate in reversed([part.strip() for part in forwarded.split(",")]):
        if candidate in trusted:
            continue
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            break
    return host


def enforce(key: str, limit: int, window: float, code: str = Code.TOO_MANY_ATTEMPTS, **params) -> None:
    """429 when `key` has already used its `limit` events in the last `window` seconds."""
    if limiter.blocked(key, limit, window):
        raise api_error(429, code, headers={"Retry-After": str(int(window))}, **params)


def spend_guest_allowance(request: Request, action: str, limit: int) -> None:
    """One use of what a guest may do per day, counted per address (a guest has no account to count on); 429 past `limit`.
    No await between the check and the count, so requests sent together cannot pass it."""
    key = f"guest:{action}:{client_ip(request)}"
    enforce(key, limit, DAY_SECONDS, Code.GUEST_ALLOWANCE_USED)
    limiter.record(key)


def refund_guest_allowance(request: Request, action: str, limit: int) -> None:
    """Give one use back: the question that spent it failed or was not charged, as a signed-in user gets it back from the quota. At most `limit` a day:
    a refused message may still have cost a model call."""
    ip = client_ip(request)
    if limiter.blocked(f"guest:{action}_refund:{ip}", limit, DAY_SECONDS):
        return
    limiter.forget_latest(f"guest:{action}:{ip}")
    limiter.record(f"guest:{action}_refund:{ip}")
