"""calls_by_purpose: the stored llm_calls of many questions, summed up per kind of call (what scripts/latency_report.py prints)."""
import pytest

from app.modules.chat.trace_stats import calls_by_purpose


def call(purpose, seconds, status="ok", first=None, prompt=0, completion=0):
    return {"purpose": purpose, "seconds": seconds, "status": status, "attempts": 1, "first_piece_seconds": first, "prompt_tokens": prompt, "completion_tokens": completion}


TRACES = [
    {"llm_calls": [call("guard", 0.8, prompt=600, completion=5), call("plan", 3.0, prompt=4000, completion=900), call("answer", 10.0, first=9.0, prompt=9000, completion=1500)]},
    {"llm_calls": [call("guard", 1.2, prompt=620, completion=5), call("answer", 20.0, first=18.0, prompt=11000, completion=2500)]},
    {"llm_calls": [call("guard", 3.0, status="timeout", prompt=0, completion=0)]},
    {"timings": {"total": 5.0}},  # an answer stored before llm_calls existed
    {"llm_calls": None},
]


def test_one_row_per_purpose_slowest_kind_first():
    rows = calls_by_purpose(TRACES)
    assert [r["purpose"] for r in rows] == ["answer", "plan", "guard"]  # ordered by the median seconds


def test_a_row_counts_calls_failures_seconds_and_tokens():
    rows = {r["purpose"]: r for r in calls_by_purpose(TRACES)}
    answer, guard = rows["answer"], rows["guard"]
    assert answer["n"] == 2 and answer["failed"] == 0 and answer["seconds_p50"] == 15.0 and answer["seconds_max"] == 20.0
    assert answer["first_piece_p50"] == 13.5 and answer["prompt_tokens_mean"] == 10000 and answer["completion_tokens_mean"] == 2000
    assert guard["n"] == 3 and guard["failed"] == 1  # the call past the guard deadline counts as failed (one cancelled on purpose does not)
    assert guard["first_piece_p50"] is None  # none of the guard's calls streams


def test_traces_without_calls_are_skipped_and_nothing_gives_no_rows():
    assert calls_by_purpose([{"timings": {}}, {"llm_calls": None}, {}]) == []
    assert calls_by_purpose([]) == []


def record(purpose, seconds, status="ok", attempts=1, first=None, first_event=None, first_thinking=None, finish_reason="stop", reasoning=None,
           cache_hit=None, cache_miss=None, prompt=0, completion=0):
    """A record as stored since the latency step 1 change: the new keys are present (None when not measured)."""
    return {"purpose": purpose, "seconds": seconds, "status": status, "attempts": attempts, "first_piece_seconds": first,
            "first_event_seconds": first_event, "first_thinking_seconds": first_thinking, "finish_reason": finish_reason, "reasoning_effort": "low",
            "thinking": None, "prompt_tokens": prompt, "completion_tokens": completion, "reasoning_tokens": reasoning,
            "prompt_cache_hit_tokens": cache_hit, "prompt_cache_miss_tokens": cache_miss}


def test_old_records_give_none_or_zero_for_the_new_columns():
    rows = {r["purpose"]: r for r in calls_by_purpose(TRACES)}
    answer = rows["answer"]
    assert answer["seconds_p95"] == pytest.approx(19.5)  # p95 of [10, 20]
    assert answer["first_piece_p90"] == pytest.approx(17.1) and answer["first_piece_p95"] == pytest.approx(17.55)  # of [9, 18]
    assert answer["first_event_p50"] is None and answer["first_event_p95"] is None
    assert answer["first_thinking_p50"] is None and answer["first_thinking_p95"] is None
    assert answer["retried"] == 0 and answer["cut"] == 0
    assert answer["reasoning_tokens_mean"] == 0 and answer["cache_hit_ratio"] is None
    assert rows["guard"]["first_piece_p90"] is None and rows["guard"]["first_piece_p95"] is None


def test_first_event_and_thinking_use_only_the_records_that_have_them():
    traces = [{"llm_calls": [record("plan", 2.0, first_event=0.5, first_thinking=1.0, first=1.5),
                             record("plan", 4.0, first_event=1.5, first_thinking=3.0),
                             record("plan", 6.0, first_event=None, first_thinking=None, first=2.5),
                             record("plan", 8.0)]}]
    (plan,) = calls_by_purpose(traces)
    assert plan["first_event_p50"] == pytest.approx(1.0) and plan["first_event_p95"] == pytest.approx(1.45)  # of [0.5, 1.5]
    assert plan["first_thinking_p50"] == pytest.approx(2.0) and plan["first_thinking_p95"] == pytest.approx(2.9)  # of [1.0, 3.0]
    assert plan["first_piece_p90"] == pytest.approx(2.4) and plan["first_piece_p95"] == pytest.approx(2.45)  # of [1.5, 2.5]


def test_retried_counts_attempts_above_one_and_cut_counts_length_or_truncated():
    traces = [{"llm_calls": [record("answer", 5.0, attempts=1),
                             record("answer", 5.0, attempts=2),
                             record("answer", 5.0, attempts=3, status="failed"),
                             record("answer", 5.0, finish_reason="length"),
                             record("answer", 5.0, status="truncated", finish_reason=None),
                             record("answer", 5.0, finish_reason="length", status="truncated")]}]
    (answer,) = calls_by_purpose(traces)
    assert answer["n"] == 6 and answer["retried"] == 2 and answer["cut"] == 3
    assert answer["failed"] == 3  # the failed one and the two truncated ones do not end ok


def test_missing_attempts_or_finish_reason_are_not_retries_or_cuts():
    traces = [{"llm_calls": [{"purpose": "guard", "seconds": 1.0, "status": "ok"}]}]
    (guard,) = calls_by_purpose(traces)
    assert guard["retried"] == 0 and guard["cut"] == 0


def test_reasoning_tokens_mean_counts_missing_as_zero():
    traces = [{"llm_calls": [record("answer", 5.0, reasoning=300), record("answer", 5.0, reasoning=None), {"purpose": "answer", "seconds": 5.0, "status": "ok"}]}]
    (answer,) = calls_by_purpose(traces)
    assert answer["reasoning_tokens_mean"] == 100


def test_cache_hit_ratio_is_hits_over_all_prompt_tokens_rounded():
    traces = [{"llm_calls": [record("answer", 5.0, cache_hit=100, cache_miss=200), record("answer", 5.0, cache_hit=0, cache_miss=0)]}]
    (answer,) = calls_by_purpose(traces)
    assert answer["cache_hit_ratio"] == 0.333  # 100 / 300


def test_cache_hit_ratio_is_none_when_no_prompt_token_was_counted():
    traces = [{"llm_calls": [record("guard", 1.0, cache_hit=0, cache_miss=0), record("guard", 1.0)]}]
    (guard,) = calls_by_purpose(traces)
    assert guard["cache_hit_ratio"] is None


def test_order_is_by_median_not_by_p95():
    traces = [{"llm_calls": [record("slow_tail", s) for s in (1.0, 1.0, 1.0, 50.0)] + [record("steady", s) for s in (2.0, 2.0, 2.0, 2.0)]}]
    assert [r["purpose"] for r in calls_by_purpose(traces)] == ["steady", "slow_tail"]


def test_a_cancelled_call_is_not_counted_as_failed():
    calls = [{"purpose": "guard", "status": s, "seconds": 1.0} for s in ("ok", "cancelled", "failed")]
    assert calls_by_purpose([{"llm_calls": calls}])[0]["failed"] == 1
