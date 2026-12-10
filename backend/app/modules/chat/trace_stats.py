"""Summaries over stored traces: the llm_calls of many questions (generation/llm_client.REQUEST_CALLS, kept in trace_info.llm_calls), summed up per kind of call.
Used by scripts/latency_report.py; no database here."""
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional

import numpy as np


def _pct(values: List[float], q: float) -> float:
    return round(float(np.percentile(values, q)), 2)


def _pct_or_none(values: List[float], q: float) -> Optional[float]:
    return _pct(values, q) if values else None


def _present(records: List[Dict[str, Any]], key: str) -> List[float]:
    """The values of key in the records that have it; older records lack the newer keys, so they count as not measured."""
    return [r[key] for r in records if r.get(key) is not None]


def calls_by_purpose(traces: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """One row per purpose (guard, plan, answer...), the slowest kind first (by median seconds): n calls, how many did not end ok (failed, cancelled, truncated,
    rejected), seconds p50 / p90 / p95 / max, the time to the first piece, first event and first thinking of the streamed ones (p50 / p90 or p95, None when none
    has it), retried (attempts above 1), cut (finish_reason length or status truncated), the mean prompt, completion and reasoning tokens, and the prompt cache hit ratio.
    Records stored before a field existed count as not measured (None) or as 0 in the means. A trace without llm_calls (stored before 20/11/2026) adds nothing."""
    by: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for trace in traces:
        for record in trace.get("llm_calls") or []:
            by[record.get("purpose") or "unspecified"].append(record)
    rows = []
    for purpose, records in by.items():
        seconds = [r["seconds"] for r in records]
        first = _present(records, "first_piece_seconds")
        hits = sum(r.get("prompt_cache_hit_tokens") or 0 for r in records)
        cached_total = hits + sum(r.get("prompt_cache_miss_tokens") or 0 for r in records)
        rows.append({"purpose": purpose, "n": len(records), "failed": sum(r.get("status") not in ("ok", "cancelled") for r in records),
                     "seconds_p50": _pct(seconds, 50), "seconds_p90": _pct(seconds, 90), "seconds_p95": _pct(seconds, 95), "seconds_max": max(seconds),
                     "first_piece_p50": _pct_or_none(first, 50), "first_piece_p90": _pct_or_none(first, 90), "first_piece_p95": _pct_or_none(first, 95),
                     "first_event_p50": _pct_or_none(_present(records, "first_event_seconds"), 50),
                     "first_event_p95": _pct_or_none(_present(records, "first_event_seconds"), 95),
                     "first_thinking_p50": _pct_or_none(_present(records, "first_thinking_seconds"), 50),
                     "first_thinking_p95": _pct_or_none(_present(records, "first_thinking_seconds"), 95),
                     "retried": sum((r.get("attempts") or 1) > 1 for r in records),
                     "cut": sum(r.get("finish_reason") == "length" or r.get("status") == "truncated" for r in records),
                     "prompt_tokens_mean": round(float(np.mean([r.get("prompt_tokens") or 0 for r in records]))),
                     "completion_tokens_mean": round(float(np.mean([r.get("completion_tokens") or 0 for r in records]))),
                     "reasoning_tokens_mean": round(float(np.mean([r.get("reasoning_tokens") or 0 for r in records]))),
                     "cache_hit_ratio": round(hits / cached_total, 3) if cached_total else None})
    return sorted(rows, key=lambda r: -r["seconds_p50"])
