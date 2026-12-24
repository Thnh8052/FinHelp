"""VT-14 Stage 2a Tier 2: run `opt_b2a` (`SLIM_SYSTEM_NT_V2` + `gate_b.first_tool_choice_v2`)
on ALL remaining 41 flipped LLM questions outside `pilot48` across the entire 370-question corpus
(19 FB150 + 18 Gold200 + 4 VI20; 6 Gold `not_available` fixed replies excluded at $0).

Zero edits to backend/. Reuses `run.py` helpers for request building, generation, judging, and metrics.

Usage:
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_tier2_flips.py --mode dry
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_tier2_flips.py --mode live --max-usd 0.15
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_tier2_flips.py --mode judge --max-usd 0.25
  backend/.venv/Scripts/python.exe versions/05_latency/vt14_concise_answer/run_tier2_flips.py --mode report
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
VERSIONS_DIR = HERE.parents[1]
E2E_DIR = VERSIONS_DIR / "04_end_to_end"

for p in (str(HERE), str(E2E_DIR), str(VERSIONS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import e2e  # noqa: E402
import gate_b  # noqa: E402
import run as vt14_run  # noqa: E402
from app.modules.generation import calculator, generator  # noqa: E402

ARM_NAME = "opt_b2a"
OUT_DIR_NAME = "opt_b2a_tier2"
VI_20_PATH = VERSIONS_DIR / "05_latency" / "vt12_calc_tool" / "results" / "a_vi.json"


def build_tier2_items() -> List[Dict[str, Any]]:
    """Build exact production requests for all flipped LLM questions outside pilot48 (0 API calls, 0 GPU)."""
    pilot_keys = {p["key"] for p in vt14_run.load_pilot()}
    fb_rows = {r["financebench_id"]: r for r in e2e.load_fb150()}
    gold_rows = {r["financebench_id"]: r for r in e2e.load_gold_v2()}
    unlisted = {r["id"]: r["unlisted"] for r in map(json.loads, open(vt14_run.UNLISTED_PATH, encoding="utf-8"))}
    stored_fb = vt14_run._load_jsonl_map(vt14_run.STORED_FB_TOOL, "id")
    stored_gold = vt14_run._load_jsonl_map(vt14_run.STORED_GOLD_TOOL, "id")

    items: List[Dict[str, Any]] = []

    # 1. FB150 remaining flips
    for qid, row in fb_rows.items():
        key = f"fb:{qid}"
        if key in pilot_keys:
            continue
        old_g = calculator.first_tool_choice(row["question"])
        new_g = gate_b.first_tool_choice_v2(row["question"])
        if old_g == new_g:
            continue
        req = e2e.build_request("production_single_doc", row)
        if req.get("fixed_kind"):
            continue
        stored = stored_fb.get(qid) or {}
        items.append({
            "key": key,
            "id": qid,
            "bucket": "tier2_fb150",
            "run": "production_single_doc",
            "lang": "en",
            "flip": f"{old_g}->{new_g}",
            "question": row["question"],
            "gold_row": row,
            "req": req,
            "stored_sha_match": (req["request_sha"] == stored.get("request_sha")) if stored.get("request_sha") else None,
            "stored_pages_match": ([c["page"] for c in req["chunks"]] == stored.get("pages")) if stored.get("pages") else None,
        })

    # 2. Gold200 remaining LLM flips (excluding fixed not_available replies)
    for qid, row in gold_rows.items():
        key = f"gold:{qid}"
        if key in pilot_keys:
            continue
        old_g = calculator.first_tool_choice(row["question"])
        new_g = gate_b.first_tool_choice_v2(row["question"])
        if old_g == new_g:
            continue
        req = e2e.build_request(e2e.MULTI, row, unlisted.get(qid, []))
        if req.get("fixed_kind"):
            continue
        stored = stored_gold.get(qid) or {}
        items.append({
            "key": key,
            "id": qid,
            "bucket": "tier2_gold200",
            "run": e2e.MULTI,
            "lang": "en",
            "flip": f"{old_g}->{new_g}",
            "question": row["question"],
            "gold_row": row,
            "req": req,
            "stored_sha_match": (req["request_sha"] == stored.get("request_sha")) if stored.get("request_sha") else None,
            "stored_pages_match": ([c["page"] for c in req["chunks"]] == stored.get("pages")) if stored.get("pages") else None,
        })

    # 3. VI20 remaining flips
    vi_rows = json.loads(VI_20_PATH.read_text(encoding="utf-8"))
    for row in vi_rows:
        qid = row["id"]
        key = f"vi:{qid}"
        if key in pilot_keys:
            continue
        q_vi = row["question_vi"]
        old_g = calculator.first_tool_choice(q_vi)
        new_g = gate_b.first_tool_choice_v2(q_vi)
        if old_g == new_g:
            continue
        gold_row = fb_rows[qid]
        base_req = e2e.build_request("production_single_doc", gold_row)
        chunks = base_req["chunks"]
        multi_doc = len({c["document_id"] for c in chunks}) > 1
        messages = generator.build_messages(generator.build_context(chunks), q_vi, multi_doc, [])
        req = {
            "chunks": chunks,
            "notes": [],
            "lang": "vi",
            "messages": messages,
            "request_sha": e2e._sha(messages),
        }
        items.append({
            "key": key,
            "id": qid,
            "bucket": "tier2_vi20",
            "run": "production_single_doc",
            "lang": "vi",
            "flip": f"{old_g}->{new_g}",
            "question": q_vi,
            "gold_row": gold_row,
            "req": req,
            "stored_sha_match": None,
            "stored_pages_match": None,
        })

    return items


async def run_live_tier2(items: List[Dict[str, Any]], max_usd: float, concurrency: int) -> None:
    out_dir = vt14_run.RESULTS_DIR / OUT_DIR_NAME
    out_dir.mkdir(parents=True, exist_ok=True)
    ans_path = out_dir / "answers.jsonl"
    cached = vt14_run._load_jsonl_map(ans_path, "key")
    todo = []
    for it in items:
        _, _, sha = vt14_run.arm_messages(ARM_NAME, it["req"]["messages"])
        prev = cached.get(it["key"])
        if prev and prev.get("arm_sha") == sha and prev.get("answer_raw") is not None:
            continue
        todo.append(it)
    if not todo:
        print(f"[{OUT_DIR_NAME}] All {len(items)} items already cached at {ans_path}")
        return

    calculator.dispatch_tool = vt14_run._traced_dispatch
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
            rec = await vt14_run._run_one(it, ARM_NAME)
            rec["flip"] = it["flip"]
            async with lock:
                spent += rec["cost_usd"]
                with open(ans_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                m = rec.get("metrics") or {}
                print(
                    f"[{OUT_DIR_NAME}] {idx:02d}/{len(todo)} {it['key']:28s} ({it['flip']:14s}) "
                    f"w={m.get('words', 0):3d} calls={rec['calls']} tools={m.get('tool_calls', 0)} dummy={m.get('dummy_tools', 0)} "
                    f"{rec['seconds']:4.1f}s ${rec['cost_usd']:.5f} (cum=${spent:.4f})",
                    flush=True,
                )
                if spent >= max_usd:
                    stop = True

    try:
        await asyncio.gather(*(worker(i + 1, it) for i, it in enumerate(todo)))
    finally:
        calculator.dispatch_tool = vt14_run._ORIG_DISPATCH
    print(f"[{OUT_DIR_NAME}] Done. Session spent=${spent:.4f} (cap=${max_usd:.4f}). Saved to {ans_path}")


def run_judges_tier2(items: List[Dict[str, Any]], max_usd: float, workers: int) -> None:
    # Reuse vt14_run.run_judges by pointing RESULTS_DIR / OUT_DIR_NAME
    out_dir = vt14_run.RESULTS_DIR / OUT_DIR_NAME
    ans_map = vt14_run._load_jsonl_map(out_dir / "answers.jsonl", "key")
    acc_path = out_dir / "judge_accuracy.jsonl"
    faith_path = out_dir / "judge_faithfulness.jsonl"
    acc_cached = vt14_run._load_jsonl_map(acc_path, "key")
    faith_cached = vt14_run._load_jsonl_map(faith_path, "key")

    key = vt14_run.judge_mod.api_key()
    post = vt14_run.judge_mod.http_post(key)
    spent = 0.0
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock
    lock = Lock()

    acc_todo = [
        (it, ans_map[it["key"]])
        for it in items
        if it["key"] in ans_map
        and ans_map[it["key"]].get("answer_raw") is not None
        and not (
            it["key"] in acc_cached
            and acc_cached[it["key"]].get("arm_sha") == ans_map[it["key"]].get("arm_sha")
            and acc_cached[it["key"]].get("grade") in vt14_run.judge_mod.LABELS
        )
    ]
    faith_todo = [
        (it, ans_map[it["key"]])
        for it in items
        if it["key"] in ans_map
        and ans_map[it["key"]].get("answer_raw") is not None
        and not (
            it["key"] in faith_cached
            and faith_cached[it["key"]].get("arm_sha") == ans_map[it["key"]].get("arm_sha")
            and faith_cached[it["key"]].get("label") in vt14_run.FAITH_MOD.LABELS
        )
    ]
    print(f"[{OUT_DIR_NAME}] Judge todo: accuracy={len(acc_todo)}, faithfulness={len(faith_todo)} (cap=${max_usd:.4f})")

    def do_acc(pair):
        nonlocal spent
        it, rec = pair
        with lock:
            if spent >= max_usd:
                return
        res = vt14_run.judge_mod.judge_one(dict(it["gold_row"]), rec, post)
        res["key"] = it["key"]
        res["arm"] = ARM_NAME
        res["arm_sha"] = rec["arm_sha"]
        with lock:
            spent += res["usd"]
            with open(acc_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            print(f"[{OUT_DIR_NAME}][acc] {it['key']:28s} {res['grade']:12s} ${res['usd']:.5f} (cum=${spent:.4f})", flush=True)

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
            print(
                f"[{OUT_DIR_NAME}][fth] {it['key']:28s} {res['label']:18s} ({res['unsupported_type']}) ${res['usd']:.5f} (cum=${spent:.4f})",
                flush=True,
            )

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(do_acc, acc_todo))
        list(ex.map(do_faith, faith_todo))
    print(f"[{OUT_DIR_NAME}] Judging done. Session spent=${spent:.4f}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("dry", "live", "judge", "report"), required=True)
    ap.add_argument("--max-usd", type=float, default=0.0)
    ap.add_argument("--concurrency", type=int, default=4)
    args = ap.parse_args()

    items = build_tier2_items()
    out_dir = vt14_run.RESULTS_DIR / OUT_DIR_NAME
    if args.mode == "dry":
        cached = vt14_run._load_jsonl_map(out_dir / "answers.jsonl", "key")
        est = vt14_run.estimate_arm_cost(items, ARM_NAME, cached)
        by_b = Counter(it["bucket"] for it in items)
        by_f = Counter(it["flip"] for it in items)
        est["by_bucket"] = dict(by_b)
        est["by_flip"] = dict(by_f)
        print(json.dumps(est, indent=2, ensure_ascii=False))
        print("\nItem list:")
        for i, it in enumerate(items, 1):
            print(f"  {i:02d}. {it['key']:28s} [{it['flip']:14s}] {it['question'][:100]}")
        return
    if args.mode == "live":
        if args.max_usd <= 0:
            sys.exit("--max-usd must be > 0 for live mode")
        asyncio.run(run_live_tier2(items, args.max_usd, args.concurrency))
        return
    if args.mode == "judge":
        if args.max_usd <= 0:
            sys.exit("--max-usd must be > 0 for judge mode")
        run_judges_tier2(items, args.max_usd, args.concurrency)
        return
    if args.mode == "report":
        s = vt14_run.summarize_arm(OUT_DIR_NAME, items)
        if s:
            print(json.dumps(s, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
