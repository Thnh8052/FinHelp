"""VT-14 Pre-Merge Verification Runner (zero edits to backend/):
- Batch A (`--batch r2_extra`): tests ALL remaining untested R2-Hybrid extra-auto questions across FB150 + Gold200 (excludes fb:00882 now locked by veto).
- Batch B (`--batch change_tool`): tests `SLIM_SYSTEM_NT_V2_1` + `compute_change` semantic tool on 12 change/growth/margin/comparison items from `pilot48`
  (incl. fb:01858, fb:00684, gold:mdg_b07_005, fb:02608, fb:00222, gold:mdg_b04_002, vi:mdg_b20_001).

Usage:
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_premerge_verify.py --batch r2_extra --mode dry
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_premerge_verify.py --batch change_tool --mode dry
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_premerge_verify.py --batch r2_extra --mode live --max-usd 0.16
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_premerge_verify.py --batch r2_extra --mode judge --max-usd 0.10
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_premerge_verify.py --batch change_tool --mode live --max-usd 0.08
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_premerge_verify.py --batch change_tool --mode judge --max-usd 0.06
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
VERSIONS_DIR = HERE.parents[1]
E2E_DIR = VERSIONS_DIR / "04_end_to_end"
for p in (str(HERE), str(E2E_DIR), str(VERSIONS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import e2e  # noqa: E402
import gate_r2_llm  # noqa: E402
import prompt_a  # noqa: E402
import run as vt14_run  # noqa: E402
import tool_change  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.modules.generation import calculator, llm_client  # noqa: E402

CHANGE_SUBSET_KEYS = (
    "fb:financebench_id_01858",
    "fb:financebench_id_00684",
    "fb:financebench_id_00917",
    "fb:financebench_id_02608",
    "fb:financebench_id_03718",
    "fb:financebench_id_00222",
    "gold:mdg_b07_005",
    "gold:mdg_b02_002",
    "gold:mdg_b09_001",
    "gold:mdg_b10_002",
    "gold:mdg_b04_002",
    "vi:mdg_b20_001",
)


def build_batch_items(batch: str) -> List[Dict[str, Any]]:
    if batch == "change_tool":
        by_key = {it["key"]: it for it in vt14_run.build_pilot_items()}
        return [by_key[k] for k in CHANGE_SUBSET_KEYS]

    # batch == "r2_extra": all non-fixed FB150/Gold200 items where R1=required but R2 Hybrid=None (auto)
    r2_map = gate_r2_llm.load_cached(gate_r2_llm.RESULTS_DIR / "classifications.jsonl")
    fb_rows = {r["financebench_id"]: r for r in e2e.load_fb150()}
    gold_rows = {r["financebench_id"]: r for r in e2e.load_gold_v2()}
    unlisted = {r["id"]: r["unlisted"] for r in map(json.loads, open(vt14_run.UNLISTED_PATH, encoding="utf-8"))}
    stored_fb = vt14_run._load_jsonl_map(vt14_run.STORED_FB_TOOL, "id")
    stored_gold = vt14_run._load_jsonl_map(vt14_run.STORED_GOLD_TOOL, "id")

    items: List[Dict[str, Any]] = []
    for k, r in r2_map.items():
        if r["source"] not in ("fb150", "gold200"):
            continue
        if r["r1_choice"] != "required":
            continue
        if gate_r2_llm.hybrid_choice(r["question"], r["r2_choice"]) is not None:
            continue
        qid = k.split(":", 1)[1]
        is_gold = k.startswith("gold:")
        row = gold_rows[qid] if is_gold else fb_rows[qid]
        req = e2e.build_request(e2e.MULTI, row, unlisted.get(qid, [])) if is_gold else e2e.build_request("production_single_doc", row)
        if req.get("fixed_kind"):
            continue
        stored = (stored_gold if is_gold else stored_fb).get(qid) or {}
        items.append({
            "key": k,
            "id": qid,
            "bucket": "r2_extra_gold" if is_gold else "r2_extra_fb",
            "run": e2e.MULTI if is_gold else "production_single_doc",
            "lang": "en",
            "question": row["question"],
            "gold_row": row,
            "req": req,
            "stored_sha_match": (req["request_sha"] == stored.get("request_sha")) if stored.get("request_sha") else None,
            "stored_pages_match": ([c["page"] for c in req["chunks"]] == stored.get("pages")) if stored.get("pages") else None,
        })
    return items


def batch_messages(batch: str, base_messages: List[Dict[str, str]]) -> Tuple[List[Dict[str, str]], str, str]:
    if batch == "change_tool":
        msgs = prompt_a.tool_messages_a2_1(base_messages)
        closing = prompt_a.tool_messages_a2_1(base_messages, lines="")[0]["content"]
    else:
        msgs = prompt_a.tool_messages_a2_1(base_messages)
        closing = prompt_a.tool_messages_a2_1(base_messages, lines="")[0]["content"]
    sha = hashlib.sha256(
        json.dumps({"batch": batch, "model": settings.DEFAULT_LLM_MODEL, "messages": msgs, "closing": closing},
                   sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return msgs, closing, sha


def _traced_dispatch_v2(name: str, arguments: str, source: str = "") -> Dict[str, Any]:
    res = tool_change.dispatch_tool_v2(name, arguments, source)
    bucket = vt14_run._TOOL_TRACE.get()
    if bucket is not None:
        bucket.append({"name": name, "arguments": arguments, "result": res})
    return res


async def _run_one_batch(item: Dict[str, Any], batch: str) -> Dict[str, Any]:
    msgs, closing, arm_sha = batch_messages(batch, item["req"]["messages"])
    first = None if batch == "r2_extra" else "required"
    calls: List[Dict[str, Any]] = []
    trace: List[Dict[str, Any]] = []
    tok_calls = llm_client.REQUEST_CALLS.set(calls)
    tok_trace = vt14_run._TOOL_TRACE.set(trace)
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
        vt14_run._TOOL_TRACE.reset(tok_trace)

    usage = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
    rec: Dict[str, Any] = {
        "key": item["key"],
        "id": item["id"],
        "bucket": item["bucket"],
        "run": item["run"],
        "lang": item["lang"],
        "arm": batch,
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
        rec["metrics"] = vt14_run.answer_metrics(rec)
    return rec


async def run_live_batch(items: List[Dict[str, Any]], batch: str, max_usd: float, concurrency: int) -> None:
    out_dir = vt14_run.RESULTS_DIR / f"premerge_{batch}"
    out_dir.mkdir(parents=True, exist_ok=True)
    ans_path = out_dir / "answers.jsonl"
    cached = vt14_run._load_jsonl_map(ans_path, "key")
    todo = []
    for it in items:
        _, _, sha = batch_messages(batch, it["req"]["messages"])
        prev = cached.get(it["key"])
        if prev and prev.get("arm_sha") == sha and prev.get("answer_raw") is not None:
            continue
        todo.append(it)
    if not todo:
        print(f"[{batch}] All {len(items)} items already cached at {ans_path}")
        return

    orig_tools = calculator.TOOLS
    orig_dispatch = calculator.dispatch_tool
    calculator.TOOLS = tool_change.TOOLS_V2
    calculator.dispatch_tool = _traced_dispatch_v2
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
            rec = await _run_one_batch(it, batch)
            async with lock:
                spent += rec["cost_usd"]
                with open(ans_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                m = rec.get("metrics") or {}
                tnames = Counter(c["name"] for c in (rec.get("tool_trace") or []))
                print(
                    f"[{batch}] {idx:02d}/{len(todo)} {it['key']:28s} w={m.get('words',0):3d} calls={rec['calls']} "
                    f"tools={dict(tnames)} {rec['seconds']:4.1f}s ${rec['cost_usd']:.5f} (cum=${spent:.4f})",
                    flush=True,
                )
                if spent >= max_usd:
                    stop = True

    try:
        await asyncio.gather(*(worker(i + 1, it) for i, it in enumerate(todo)))
    finally:
        calculator.TOOLS = orig_tools
        calculator.dispatch_tool = orig_dispatch
    print(f"[{batch}] Done. Session spent=${spent:.4f} (cap=${max_usd:.4f}). Saved to {ans_path}")


def run_judges_batch(items: List[Dict[str, Any]], batch: str, max_usd: float, workers: int) -> None:
    out_dir = vt14_run.RESULTS_DIR / f"premerge_{batch}"
    ans_map = vt14_run._load_jsonl_map(out_dir / "answers.jsonl", "key")
    acc_path = out_dir / "judge_accuracy.jsonl"
    faith_path = out_dir / "judge_faithfulness.jsonl"
    acc_cached = vt14_run._load_jsonl_map(acc_path, "key")
    faith_cached = vt14_run._load_jsonl_map(faith_path, "key")

    key = vt14_run.judge_mod.api_key()
    post = vt14_run.judge_mod.http_post(key)
    spent = 0.0
    lock = Lock()

    acc_todo = [
        (it, ans_map[it["key"]])
        for it in items
        if it["key"] in ans_map and ans_map[it["key"]].get("answer_raw") is not None
        and not (it["key"] in acc_cached and acc_cached[it["key"]].get("arm_sha") == ans_map[it["key"]].get("arm_sha")
                 and acc_cached[it["key"]].get("grade") in vt14_run.judge_mod.LABELS)
    ]
    faith_todo = [
        (it, ans_map[it["key"]])
        for it in items
        if it["key"] in ans_map and ans_map[it["key"]].get("answer_raw") is not None
        and not (it["key"] in faith_cached and faith_cached[it["key"]].get("arm_sha") == ans_map[it["key"]].get("arm_sha")
                 and faith_cached[it["key"]].get("label") in vt14_run.FAITH_MOD.LABELS)
    ]
    print(f"[{batch}] Judge todo: accuracy={len(acc_todo)}, faithfulness={len(faith_todo)} (cap=${max_usd:.4f})")

    def do_acc(pair):
        nonlocal spent
        it, rec = pair
        with lock:
            if spent >= max_usd:
                return
        res = vt14_run.judge_mod.judge_one(dict(it["gold_row"]), rec, post)
        res["key"] = it["key"]
        res["arm"] = batch
        res["arm_sha"] = rec["arm_sha"]
        with lock:
            spent += res["usd"]
            with open(acc_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            print(f"[{batch}][acc] {it['key']:28s} {res['grade']:12s} ${res['usd']:.5f} (cum=${spent:.4f})", flush=True)

    def do_faith(pair):
        nonlocal spent
        it, rec = pair
        with lock:
            if spent >= max_usd:
                return
        res = vt14_run._faith_one(it, rec, post)
        with lock:
            spent += res["usd"]
            with open(faith_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            print(f"[{batch}][fth] {it['key']:28s} {res['label']:18s} ({res['unsupported_type']}) ${res['usd']:.5f} (cum=${spent:.4f})", flush=True)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(do_acc, acc_todo))
        list(ex.map(do_faith, faith_todo))
    print(f"[{batch}] Judging done. Session spent=${spent:.4f}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", choices=("r2_extra", "change_tool"), required=True)
    ap.add_argument("--mode", choices=("dry", "live", "judge"), required=True)
    ap.add_argument("--max-usd", type=float, default=0.0)
    ap.add_argument("--concurrency", type=int, default=4)
    args = ap.parse_args()

    items = build_batch_items(args.batch)
    out_dir = vt14_run.RESULTS_DIR / f"premerge_{args.batch}"
    if args.mode == "dry":
        cached = vt14_run._load_jsonl_map(out_dir / "answers.jsonl", "key")
        gen_usd = judge_usd = faith_usd = 0.0
        todo = 0
        for it in items:
            msgs, _, sha = batch_messages(args.batch, it["req"]["messages"])
            pt = e2e._prompt_tokens(msgs) + 90  # include compute_change tool schema
            if it["key"] in cached and cached[it["key"]].get("arm_sha") == sha and cached[it["key"]].get("answer_raw") is not None:
                continue
            todo += 1
            est_out = 450
            if args.batch == "r2_extra":
                gen_usd += (pt * 1.0 * settings.LLM_PRICE_MISS_PER_M + est_out * settings.LLM_PRICE_OUTPUT_PER_M) / 1e6
            else:
                gen_usd += (pt * 1.25 * settings.LLM_PRICE_MISS_PER_M + pt * 1.0 * settings.LLM_PRICE_HIT_PER_M + est_out * settings.LLM_PRICE_OUTPUT_PER_M) / 1e6
            judge_usd += 1200 * vt14_run.judge_mod.PRICE["in"] + 120 * vt14_run.judge_mod.PRICE["out"]
            faith_usd += (pt + 500) * vt14_run.FAITH_MOD.PRICE["in"] + 150 * vt14_run.FAITH_MOD.PRICE["out"]
        print(json.dumps({
            "batch": args.batch,
            "total_items": len(items),
            "todo_items": todo,
            "by_bucket": dict(Counter(it["bucket"] for it in items)),
            "pages_parity": f"{sum(1 for it in items if it['stored_pages_match'] is True)}/{sum(1 for it in items if it['stored_pages_match'] is not None)}",
            "est_gen_usd": round(gen_usd, 4),
            "est_judge_usd": round(judge_usd, 4),
            "est_faith_usd": round(faith_usd, 4),
            "est_total_usd": round(gen_usd + judge_usd + faith_usd, 4),
        }, indent=2, ensure_ascii=False))
        return
    if args.mode == "live":
        if args.max_usd <= 0:
            sys.exit("--max-usd must be > 0")
        asyncio.run(run_live_batch(items, args.batch, args.max_usd, args.concurrency))
        return
    if args.mode == "judge":
        if args.max_usd <= 0:
            sys.exit("--max-usd must be > 0")
        run_judges_batch(items, args.batch, args.max_usd, args.concurrency)


if __name__ == "__main__":
    main()
