"""VT-14 experiment runner: compare HEAD (SYSTEM_V5_NT) vs Option A (prompt_a) on the frozen 48-question pilot.

Zero edits to backend/. Reuses production e2e.build_request, calculator.answer, e2e.finish (policy.clean + review.run_checks),
judge.py (gpt-6-luna accuracy), and faithfulness/run.py (gpt-6-luna groundedness).

Usage:
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run.py --arm head --mode dry
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run.py --arm opt_a --mode dry
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run.py --arm head --mode live --max-usd 0.22
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run.py --arm opt_a --mode live --max-usd 0.25
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run.py --arm head --mode judge --max-usd 0.10
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run.py --mode report
"""
from __future__ import annotations

import argparse
import asyncio
import contextvars
import hashlib
import json
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
VERSIONS_DIR = HERE.parents[1]
E2E_DIR = VERSIONS_DIR / "04_end_to_end"
FAITH_DIR = VERSIONS_DIR / "06_external" / "faithfulness"

for p in (str(HERE), str(E2E_DIR), str(VERSIONS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import e2e  # noqa: E402
import gate_b  # noqa: E402
import judge as judge_mod  # noqa: E402
import prompt_a  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.modules.generation import calculator, generator, llm_client  # noqa: E402

PILOT_PATH = HERE / "pilot48.json"
RESULTS_DIR = HERE / "results"
UNLISTED_PATH = E2E_DIR / "production_multi_doc" / "results" / "unlisted.jsonl"
STORED_FB_TOOL = VERSIONS_DIR / "05_latency" / "vt12_calc_tool" / "results" / "a_single" / "answers.jsonl"
STORED_GOLD_TOOL = VERSIONS_DIR / "05_latency" / "vt12_calc_tool" / "results" / "multi_nt_req_200" / "answers.jsonl"

# Faithfulness judge prompt copied from versions/06_external/faithfulness/run.py (exact parity)
import importlib.util as _ilu  # noqa: E402


def _load_faith_module():
    spec = _ilu.spec_from_file_location("vt14_faith_run", FAITH_DIR / "run.py")
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FAITH_MOD = _load_faith_module()

# Per-task ContextVar for safe concurrent tool-call tracing
_TOOL_TRACE: contextvars.ContextVar[Optional[List[Dict[str, Any]]]] = contextvars.ContextVar("vt14_tool_trace", default=None)
_ORIG_DISPATCH = calculator.dispatch_tool


def _traced_dispatch(name: str, arguments: str, source: str = "") -> Dict[str, Any]:
    res = _ORIG_DISPATCH(name, arguments, source)
    bucket = _TOOL_TRACE.get()
    if bucket is not None:
        bucket.append({"name": name, "arguments": arguments, "result": res})
    return res


# ------------------------------------------------------------------ metrics
def word_count(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def has_calc_label(text: str) -> bool:
    return bool(re.search(r"(?im)^(?:#+\s*|\*{1,2})?(?:calculation|cách tính)\b", text or ""))


def has_notes_section(text: str) -> bool:
    return bool(
        re.search(r"(?im)^(?:#+\s*|\*{1,2})?(?:notes?|lưu ý|ghi chú)\s*:?\*{0,2}\s*$", text or "")
        or re.search(r"(?im)^(?:\*{1,2})(?:notes?|lưu ý|ghi chú):(?:\*{1,2})?", text or "")
        or re.search(r"(?im)^(?:notes?|lưu ý|ghi chú)\s*:\s+\S", text or "")
    )


_NON_NUMERIC_HEADER = re.compile(
    r"^(?:metric|metrics|company|entity|period|fiscal\s*year|year|unit|units|region|segment|item|line\s*item|description|"
    r"chỉ\s*tiêu|công\s*ty|kỳ|năm|năm\s*tài\s*chính|đơn\s*vị|mục|phân\s*khúc|khu\s*vực)$",
    re.I,
)
_PERIOD_CELL = re.compile(
    r"^(?:(?:FY|Q[1-4]|H[12])\s*)?(?:19|20)\d\d(?:\s*[-–—]\s*(?:(?:FY|Q[1-4]|H[12])\s*)?(?:19|20)\d\d)?(?:\s*\(.*\))?$|"
    r"\b(?:months?\s+ended|year\s+ended|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|tháng|kết\s+thúc)\b",
    re.I,
)


def table_shape(text: str) -> Tuple[bool, int, int]:
    """Return (has_table, data_rows, numeric_value_cols), counting only true numeric data columns (not Period/Unit/Company text columns)."""
    tlines = [l.strip() for l in (text or "").splitlines() if l.strip().startswith("|")]
    if len(tlines) < 3:
        return False, 0, 0
    non_sep = [l for l in tlines if not re.fullmatch(r"[\|\s:\-]+", l)]
    if len(non_sep) < 2:
        return False, 0, 0
    headers = [c.strip().strip("*") for c in non_sep[0].strip("|").split("|")]
    rows = [[c.strip() for c in row.strip("|").split("|")] for row in non_sep[1:]]
    num_cols = 0
    for ci, h in enumerate(headers):
        if _NON_NUMERIC_HEADER.fullmatch(h):
            continue
        vals = [re.sub(r"\[\d+\]", "", row[ci]).replace("**", "").strip() if ci < len(row) else "" for row in rows]
        if any(re.search(r"\d", v) and not _PERIOD_CELL.search(v) for v in vals):
            num_cols += 1
    return True, len(rows), num_cols


def has_raw_4dec_float(text: str) -> bool:
    return bool(re.search(r"\b\d+\.\d{4,}\b", text or ""))


def max_figure_repeat(text: str) -> int:
    no_cites = re.sub(r"\[\d+\]", "", text or "")
    nums = re.findall(r"(?<![A-Za-z0-9])\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+", no_cites)
    return max(Counter(nums).values()) if nums else 0


def cite_counts(text: str) -> Tuple[int, int]:
    all_c = re.findall(r"\[(\d+)\]", text or "")
    return len(all_c), len(set(all_c))


def is_dummy_tool_call(call: Dict[str, Any]) -> bool:
    if call.get("name") != "calculate":
        return False
    try:
        expr = str(json.loads(call.get("arguments") or "{}").get("expression") or "").strip()
    except ValueError:
        return False
    if not expr:
        return False
    if re.fullmatch(r"[\d,.\s()$%+-]+", expr) and not re.search(r"[\d)]\s*[+\-*/]\s*[\d(]", expr):
        return True
    return bool(re.search(r"(?:[+-]\s*0|\*\s*1|/\s*1)\s*$", expr))


def has_vi_decimal_comma(text: str) -> bool:
    # e.g. "75,9%" or "0,76" (not "3,624" thousands grouping)
    return bool(re.search(r"(?<!\d)\d+,\d{1,2}(?!\d)", text or "") or re.search(r"(?<!\d)0,\d{3,}", text or ""))


def answer_metrics(rec: Dict[str, Any]) -> Dict[str, Any]:
    text = rec.get("answer_shown") or ""
    ht, rows, vcols = table_shape(text)
    hc = has_calc_label(text)
    hn = has_notes_section(text)
    c_all, c_uniq = cite_counts(text)
    trace = rec.get("tool_trace") or []
    findings = rec.get("findings") or []
    unverified = [f for f in findings if f.get("check") == "figure"]
    wrong_lang = [f for f in findings if f.get("check") == "language"]
    invalid_cite = [f for f in findings if f.get("check") == "citation"]
    wrong_arith = [f for f in findings if f.get("check") == "arithmetic"]
    return {
        "words": word_count(text),
        "short_words": word_count(rec.get("short_answer") or ""),
        "has_calc": hc,
        "has_table": ht,
        "has_notes": hn,
        "has_all_three": hc and ht and hn,
        "one_row_table": ht and rows == 1,
        "one_val_col_table": ht and vcols == 1,
        "raw_4dec": has_raw_4dec_float(text),
        "max_fig_repeat": max_figure_repeat(text),
        "cite_total": c_all,
        "cite_unique": c_uniq,
        "tool_calls": len(trace),
        "dummy_tools": sum(is_dummy_tool_call(c) for c in trace),
        "has_dsml": calculator.TOOL_MARKUP in (rec.get("answer_raw") or ""),
        "vi_decimal_comma": has_vi_decimal_comma(text) if rec.get("lang") == "vi" else False,
        "unverified_figs": len(unverified),
        "wrong_lang": len(wrong_lang),
        "invalid_cites": len(invalid_cite),
        "wrong_arith": len(wrong_arith),
    }


# ------------------------------------------------------------------ loading pilot & requests
def load_pilot() -> List[Dict[str, Any]]:
    return json.loads(PILOT_PATH.read_text(encoding="utf-8"))


def _load_jsonl_map(path: Path, key_field: str = "key") -> Dict[str, Dict[str, Any]]:
    if not path.exists():
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[r[key_field]] = r
    return out


def build_pilot_items() -> List[Dict[str, Any]]:
    """Build exact production requests for all 48 pilot items (0 API calls, 0 GPU)."""
    fb_rows = {r["financebench_id"]: r for r in e2e.load_fb150()}
    gold_rows = {r["financebench_id"]: r for r in e2e.load_gold_v2()}
    unlisted = {r["id"]: r["unlisted"] for r in map(json.loads, open(UNLISTED_PATH, encoding="utf-8"))}
    stored_fb = _load_jsonl_map(STORED_FB_TOOL, "id")
    stored_gold = _load_jsonl_map(STORED_GOLD_TOOL, "id")

    items = []
    for spec in load_pilot():
        qid = spec["id"]
        is_multi = spec["run"] == e2e.MULTI
        gold_row = gold_rows[qid] if is_multi else fb_rows[qid]
        if spec["lang"] == "vi":
            # Reuse the exact English item's retrieved chunks, build Vietnamese prompt identically to production
            base_req = e2e.build_request(e2e.MULTI, gold_row, unlisted.get(qid, [])) if is_multi else e2e.build_request("production_single_doc", gold_row)
            q_vi = spec["question_vi"]
            chunks = base_req["chunks"]
            multi_doc = len({c["document_id"] for c in chunks}) > 1
            # Pass through production notes for multi-doc conflicts/unlisted if any; single-doc has clean scope
            messages = generator.build_messages(generator.build_context(chunks), q_vi, multi_doc, [])
            req = {
                "chunks": chunks,
                "notes": [],
                "lang": "vi",
                "messages": messages,
                "request_sha": e2e._sha(messages),
            }
            stored_sha = None
            stored_pages = [c["page"] for c in chunks]
        else:
            req = e2e.build_request(e2e.MULTI, gold_row, unlisted.get(qid, [])) if is_multi else e2e.build_request("production_single_doc", gold_row)
            assert not req.get("fixed_kind"), f"Pilot item {spec['key']} became a fixed reply: {req.get('fixed_kind')}"
            stored = (stored_gold if is_multi else stored_fb).get(qid) or {}
            stored_sha = stored.get("request_sha")
            stored_pages = stored.get("pages")

        items.append({
            **spec,
            "question": spec.get("question_vi") or gold_row["question"],
            "gold_row": gold_row,
            "req": req,
            "stored_sha_match": (req["request_sha"] == stored_sha) if stored_sha else None,
            "stored_pages_match": ([c["page"] for c in req["chunks"]] == stored_pages) if stored_pages else None,
        })
    return items


def arm_messages(arm: str, base_messages: List[Dict[str, str]]) -> Tuple[List[Dict[str, str]], str, str]:
    """Return (tool_messages, closing_system, arm_request_sha) for an arm."""
    if arm == "head":
        msgs = generator.tool_messages(base_messages)
        closing = generator.tool_messages(base_messages, lines="")[0]["content"]
    elif arm == "opt_a":
        msgs = prompt_a.tool_messages_a(base_messages)
        closing = prompt_a.tool_messages_a(base_messages, lines="")[0]["content"]
    elif arm in ("opt_a2", "opt_b2a", "opt_r3_auto"):
        msgs = prompt_a.tool_messages_a2(base_messages)
        closing = prompt_a.tool_messages_a2(base_messages, lines="")[0]["content"]
    else:
        raise ValueError(f"Unknown arm: {arm!r}")
    sha = hashlib.sha256(
        json.dumps({"arm": arm, "model": settings.DEFAULT_LLM_MODEL, "messages": msgs, "closing": closing},
                   sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return msgs, closing, sha


# ------------------------------------------------------------------ dry run
def estimate_arm_cost(items: List[Dict[str, Any]], arm: str, cached: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Conservative cost estimate matching VT-13 / e2e formulas: round 1 uncached + round 2 cached + output + judges."""
    gen_usd = 0.0
    judge_usd = 0.0
    faith_usd = 0.0
    todo = 0
    prompt_toks = []
    for it in items:
        msgs, _, sha = arm_messages(arm, it["req"]["messages"])
        pt = e2e._prompt_tokens(msgs)
        prompt_toks.append(pt)
        if it["key"] in cached and cached[it["key"]].get("arm_sha") == sha and cached[it["key"]].get("answer_raw") is not None:
            continue
        todo += 1
        # Typical tool-mode: round 1 uncached input (~pt) + 100 out; round 2 cached input (~pt) + ~650 out (head) / ~400 out (opt_a)
        est_out = 750 if arm == "head" else 500
        # Be conservative: assume 1.25x uncached input + 1.0x cached input
        gen_usd += (pt * 1.25 * settings.LLM_PRICE_MISS_PER_M + pt * 1.0 * settings.LLM_PRICE_HIT_PER_M + est_out * settings.LLM_PRICE_OUTPUT_PER_M) / 1e6
        # Accuracy judge (gpt-6-luna): ~1,200 in + 120 out
        judge_usd += 1200 * judge_mod.PRICE["in"] + 120 * judge_mod.PRICE["out"]
        # Faithfulness judge (gpt-6-luna): ~(pt + 500) in + 150 out
        faith_usd += (pt + 500) * FAITH_MOD.PRICE["in"] + 150 * FAITH_MOD.PRICE["out"]
    return {
        "arm": arm,
        "total_items": len(items),
        "todo_items": todo,
        "cached_items": len(items) - todo,
        "prompt_tokens_median": round(statistics.median(prompt_toks), 1),
        "prompt_tokens_mean": round(statistics.mean(prompt_toks), 1),
        "est_gen_usd": round(gen_usd, 4),
        "est_judge_usd": round(judge_usd, 4),
        "est_faith_usd": round(faith_usd, 4),
        "est_total_usd": round(gen_usd + judge_usd + faith_usd, 4),
        "pages_parity": f"{sum(1 for it in items if it['stored_pages_match'] is True)}/{sum(1 for it in items if it['stored_pages_match'] is not None)}",
        "sha_parity": f"{sum(1 for it in items if it['stored_sha_match'] is True)}/{sum(1 for it in items if it['stored_sha_match'] is not None)}",
    }


def _arm_first_tool_choice(arm: str, question: str) -> Optional[str]:
    if arm == "opt_b2a":
        return gate_b.first_tool_choice_v2(question)
    if arm == "opt_r3_auto":
        return None
    return calculator.first_tool_choice(question)


# ------------------------------------------------------------------ live generation
async def _run_one(item: Dict[str, Any], arm: str) -> Dict[str, Any]:
    msgs, closing, arm_sha = arm_messages(arm, item["req"]["messages"])
    first = _arm_first_tool_choice(arm, item["question"])
    calls: List[Dict[str, Any]] = []
    trace: List[Dict[str, Any]] = []
    tok_calls = llm_client.REQUEST_CALLS.set(calls)
    tok_trace = _TOOL_TRACE.set(trace)
    t0 = time.perf_counter()
    raw, error = None, None
    try:
        raw = await calculator.answer(
            msgs,
            purpose="answer",
            first_tool_choice=first,
            closing_system=closing,
        )
    except llm_client.LLMUnavailableError as exc:
        error = f"{type(exc).__name__}: {getattr(exc, 'code', '')}"
    finally:
        llm_client.REQUEST_CALLS.reset(tok_calls)
        _TOOL_TRACE.reset(tok_trace)

    usage = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
    rec: Dict[str, Any] = {
        "key": item["key"],
        "id": item["id"],
        "bucket": item["bucket"],
        "run": item["run"],
        "lang": item["lang"],
        "arm": arm,
        "arm_sha": arm_sha,
        "request_sha": item["req"]["request_sha"],
        "question": item["question"],
        "first_tool_choice": first,
        "excerpts": len(item["req"]["chunks"]),
        "pages": [c["page"] for c in item["req"]["chunks"]],
        "notes": item["req"]["notes"],
        "answer_raw": raw,
        "error": error,
        "tool_trace": trace,
        "calls": len(calls),
        "usage": usage,
        "cost_usd": round(e2e.cost_usd(usage), 6),
        "seconds": round(time.perf_counter() - t0, 2),
        "written_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if raw is not None:
        rec.update(e2e.finish(raw, item["req"]["chunks"], item["lang"]))
        rec["metrics"] = answer_metrics(rec)
    return rec


async def run_live(items: List[Dict[str, Any]], arm: str, max_usd: float, concurrency: int = 4) -> None:
    out_dir = RESULTS_DIR / arm
    out_dir.mkdir(parents=True, exist_ok=True)
    ans_path = out_dir / "answers.jsonl"
    cached = _load_jsonl_map(ans_path, "key")
    todo = []
    for it in items:
        _, _, sha = arm_messages(arm, it["req"]["messages"])
        prev = cached.get(it["key"])
        if prev and prev.get("arm_sha") == sha and prev.get("answer_raw") is not None:
            continue
        todo.append(it)
    if not todo:
        print(f"[{arm}] All {len(items)} items already cached at {ans_path}")
        return

    calculator.dispatch_tool = _traced_dispatch
    spent = 0.0
    sem = asyncio.Semaphore(concurrency)
    lock = asyncio.Lock()
    stop = False

    async def worker(idx: int, it: Dict[str, Any]):
        nonlocal spent, stop
        async with sem:
            async with lock:
                if stop or spent >= max_usd:
                    stop = True
                    return
            rec = await _run_one(it, arm)
            async with lock:
                spent += rec["cost_usd"]
                with open(ans_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                m = rec.get("metrics") or {}
                print(
                    f"[{arm}] {idx:02d}/{len(todo)} {it['key']:28s} "
                    f"w={m.get('words', 0):3d} calls={rec['calls']} dummy={m.get('dummy_tools', 0)} "
                    f"C/T/N={int(m.get('has_calc',0))}/{int(m.get('has_table',0))}/{int(m.get('has_notes',0))} "
                    f"{rec['seconds']:4.1f}s ${rec['cost_usd']:.5f} (cum=${spent:.4f})",
                    flush=True,
                )
                if spent >= max_usd:
                    stop = True

    try:
        await asyncio.gather(*(worker(i + 1, it) for i, it in enumerate(todo)))
    finally:
        calculator.dispatch_tool = _ORIG_DISPATCH
    print(f"[{arm}] Done. Session spent=${spent:.4f} (cap=${max_usd:.4f}). Saved to {ans_path}")


# ------------------------------------------------------------------ judge (accuracy + faithfulness)
def _faith_one(item: Dict[str, Any], rec: Dict[str, Any], post) -> Dict[str, Any]:
    chunks_fmt = [
        {"header": f"{c.get('document_label') or c.get('document_id')} p.{c.get('page')}", "content": c.get("content", "")}
        for c in item["req"]["chunks"]
    ]
    user = (
        f"Question: {item['question']}\n\n"
        f"Provided excerpts:\n{FAITH_MOD.format_excerpts(chunks_fmt)}\n\n"
        f"System answer to audit:\n{rec.get('answer_shown') or ''}"
    )
    body = {
        "model": FAITH_MOD.MODEL,
        "messages": [{"role": "system", "content": FAITH_MOD.SYSTEM}, {"role": "user", "content": user}],
        "max_completion_tokens": 600,
        "reasoning_effort": "low",
        "response_format": {"type": "json_object"},
    }
    out = {"key": item["key"], "id": item["id"], "arm": rec["arm"], "arm_sha": rec["arm_sha"], "label": "", "has_contradiction": False,
           "unsupported_type": "", "unsupported_claims": [], "reason": "", "usage": {}, "usd": 0.0, "error": ""}
    delay = 2.0
    for _ in range(3):
        try:
            resp = post(body)
            out["usage"] = resp.get("usage") or {}
            parsed = json.loads(resp["choices"][0]["message"].get("content") or "{}")
            out["label"] = str(parsed.get("label", ""))
            out["has_contradiction"] = bool(parsed.get("has_contradiction", False))
            out["unsupported_type"] = str(parsed.get("unsupported_type", ""))
            out["unsupported_claims"] = list(parsed.get("unsupported_claims") or [])
            out["reason"] = str(parsed.get("reason", ""))
            out["error"] = ""
            if out["label"] in FAITH_MOD.LABELS:
                break
            out["error"] = f"bad label: {out['label']}"
        except urllib.error.HTTPError as e:
            out["error"] = f"HTTP {e.code}"
            if e.code < 500 and e.code != 429:
                break
        except (OSError, TimeoutError, ValueError, KeyError) as e:
            out["error"] = type(e).__name__
        time.sleep(delay)
        delay *= 2
    u = out["usage"]
    out["usd"] = round(u.get("prompt_tokens", 0) * FAITH_MOD.PRICE["in"] + u.get("completion_tokens", 0) * FAITH_MOD.PRICE["out"], 9)
    return out


def run_judges(items: List[Dict[str, Any]], arm: str, max_usd: float, workers: int = 4) -> None:
    out_dir = RESULTS_DIR / arm
    ans_map = _load_jsonl_map(out_dir / "answers.jsonl", "key")
    acc_path = out_dir / "judge_accuracy.jsonl"
    faith_path = out_dir / "judge_faithfulness.jsonl"
    acc_cached = _load_jsonl_map(acc_path, "key")
    faith_cached = _load_jsonl_map(faith_path, "key")

    key = judge_mod.api_key()
    post = judge_mod.http_post(key)
    spent = 0.0
    lock = Lock()

    acc_todo = [
        (it, ans_map[it["key"]])
        for it in items
        if it["key"] in ans_map
        and ans_map[it["key"]].get("answer_raw") is not None
        and not (it["key"] in acc_cached and acc_cached[it["key"]].get("arm_sha") == ans_map[it["key"]].get("arm_sha") and acc_cached[it["key"]].get("grade") in judge_mod.LABELS)
    ]
    faith_todo = [
        (it, ans_map[it["key"]])
        for it in items
        if it["key"] in ans_map
        and ans_map[it["key"]].get("answer_raw") is not None
        and not (it["key"] in faith_cached and faith_cached[it["key"]].get("arm_sha") == ans_map[it["key"]].get("arm_sha") and faith_cached[it["key"]].get("label") in FAITH_MOD.LABELS)
    ]
    print(f"[{arm}] Judge todo: accuracy={len(acc_todo)}, faithfulness={len(faith_todo)} (cap=${max_usd:.4f})")

    def do_acc(pair):
        nonlocal spent
        it, rec = pair
        with lock:
            if spent >= max_usd:
                return
        # For VI questions, judge against the English gold reference (gpt-6-luna handles bilingual comparison cleanly)
        gold_for_judge = dict(it["gold_row"])
        res = judge_mod.judge_one(gold_for_judge, rec, post)
        res["key"] = it["key"]
        res["arm"] = arm
        res["arm_sha"] = rec["arm_sha"]
        with lock:
            spent += res["usd"]
            with open(acc_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            print(f"[{arm}][acc] {it['key']:28s} {res['grade']:12s} ${res['usd']:.5f} (cum=${spent:.4f})", flush=True)

    def do_faith(pair):
        nonlocal spent
        it, rec = pair
        with lock:
            if spent >= max_usd:
                return
        res = _faith_one(it, rec, post)
        with lock:
            spent += res["usd"]
            with open(faith_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            print(f"[{arm}][fth] {it['key']:28s} {res['label']:18s} ({res['unsupported_type']}) ${res['usd']:.5f} (cum=${spent:.4f})", flush=True)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(do_acc, acc_todo))
        list(ex.map(do_faith, faith_todo))
    print(f"[{arm}] Judging done. Session spent=${spent:.4f}")


# ------------------------------------------------------------------ report
def summarize_arm(arm: str, items: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    out_dir = RESULTS_DIR / arm
    ans = _load_jsonl_map(out_dir / "answers.jsonl", "key")
    if not ans:
        return None
    acc = _load_jsonl_map(out_dir / "judge_accuracy.jsonl", "key")
    fth = _load_jsonl_map(out_dir / "judge_faithfulness.jsonl", "key")
    rows = [ans[it["key"]] for it in items if it["key"] in ans and ans[it["key"]].get("answer_raw") is not None]
    ms = [answer_metrics(r) for r in rows]
    n = len(rows)
    words = [m["words"] for m in ms]
    secs = [r.get("seconds", 0) for r in rows]
    out_toks = [r.get("usage", {}).get("completion_tokens", 0) for r in rows]
    acc_grades = Counter(acc[r["key"]]["grade"] for r in rows if r["key"] in acc)
    fth_labels = Counter(fth[r["key"]]["label"] for r in rows if r["key"] in fth)
    fth_types = Counter(fth[r["key"]]["unsupported_type"] for r in rows if r["key"] in fth and fth[r["key"]]["label"] != "grounded")

    by_bucket = {}
    for b in dict.fromkeys(it["bucket"] for it in items):
        b_rows = [r for r in rows if r["bucket"] == b]
        if not b_rows:
            continue
        b_ms = [answer_metrics(r) for r in b_rows]
        by_bucket[b] = {
            "n": len(b_rows),
            "median_w": round(statistics.median(m["words"] for m in b_ms), 1),
            "mean_w": round(statistics.mean(m["words"] for m in b_ms), 1),
            "all_three": sum(m["has_all_three"] for m in b_ms),
            "notes": sum(m["has_notes"] for m in b_ms),
            "correct": sum(1 for r in b_rows if acc.get(r["key"], {}).get("grade") == "correct"),
            "grounded": sum(1 for r in b_rows if fth.get(r["key"], {}).get("label") == "grounded"),
        }

    return {
        "arm": arm,
        "n": n,
        "median_words": round(statistics.median(words), 1),
        "mean_words": round(statistics.mean(words), 1),
        "p90_words": sorted(words)[min(n - 1, int(round(0.9 * (n - 1))))],
        "median_out_tokens": round(statistics.median(out_toks), 1),
        "median_sec": round(statistics.median(secs), 2),
        "p95_sec": round(sorted(secs)[min(n - 1, int(round(0.95 * (n - 1))))], 2),
        "total_gen_usd": round(sum(r.get("cost_usd", 0) for r in rows), 4),
        "calc_pct": round(100 * sum(m["has_calc"] for m in ms) / n, 1),
        "table_pct": round(100 * sum(m["has_table"] for m in ms) / n, 1),
        "notes_pct": round(100 * sum(m["has_notes"] for m in ms) / n, 1),
        "all_three_pct": round(100 * sum(m["has_all_three"] for m in ms) / n, 1),
        "one_row_or_1col_tables": sum(m["one_row_table"] or m["one_val_col_table"] for m in ms),
        "raw_4dec_pct": round(100 * sum(m["raw_4dec"] for m in ms) / n, 1),
        "repeat_3plus_pct": round(100 * sum(m["max_fig_repeat"] >= 3 for m in ms) / n, 1),
        "dummy_tool_calls": sum(m["dummy_tools"] for m in ms),
        "dsml_leaks": sum(m["has_dsml"] for m in ms),
        "vi_dec_comma": sum(m["vi_decimal_comma"] for m in ms),
        "unverified_figs_total": sum(m["unverified_figs"] for m in ms),
        "accuracy": dict(acc_grades),
        "faithfulness": dict(fth_labels),
        "unsupported_types": dict(fth_types),
        "by_bucket": by_bucket,
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=("head", "opt_a", "opt_a2", "opt_b2a", "opt_r3_auto"), default="head")
    ap.add_argument("--mode", choices=("dry", "live", "judge", "report"), required=True)
    ap.add_argument("--max-usd", type=float, default=0.0)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--only-gate-flips", action="store_true", help="Only run/judge items where gate_b differs from HEAD calculator.first_tool_choice")
    ap.add_argument("--only-missing-auto", action="store_true", help="Only run/judge items that do not already have an opt_a2/opt_b2a run with first_tool_choice=None")
    args = ap.parse_args()

    items = build_pilot_items()
    if args.only_gate_flips:
        items = [it for it in items if calculator.first_tool_choice(it["question"]) != gate_b.first_tool_choice_v2(it["question"])]
    if args.only_missing_auto:
        a2_map = _load_jsonl_map(RESULTS_DIR / "opt_a2" / "answers.jsonl", "key")
        b2_map = _load_jsonl_map(RESULTS_DIR / "opt_b2a" / "answers.jsonl", "key")
        have_none = {k for k, r in a2_map.items() if r.get("first_tool_choice") is None} | {
            k for k, r in b2_map.items() if r.get("first_tool_choice") is None
        }
        items = [it for it in items if it["key"] not in have_none]
    if args.mode == "dry":
        arms = (args.arm,) if args.only_missing_auto else ("head", "opt_a", "opt_a2", "opt_b2a", "opt_r3_auto")
        for arm in arms:
            cached = _load_jsonl_map(RESULTS_DIR / arm / "answers.jsonl", "key")
            print(json.dumps(estimate_arm_cost(items, arm, cached), indent=2, ensure_ascii=False))
        return
    if args.mode == "live":
        if args.max_usd <= 0:
            sys.exit("--max-usd must be > 0 for live mode")
        asyncio.run(run_live(items, args.arm, args.max_usd, args.concurrency))
        return
    if args.mode == "judge":
        if args.max_usd <= 0:
            sys.exit("--max-usd must be > 0 for judge mode")
        run_judges(items, args.arm, args.max_usd, args.concurrency)
        return
    if args.mode == "report":
        for arm in ("head", "opt_a", "opt_a2", "opt_b2a", "opt_r3_auto"):
            s = summarize_arm(arm, items)
            if s:
                print(json.dumps(s, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
