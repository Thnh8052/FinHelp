"""Phase 3: Generate fresh DeepSeek API snapshots for Retrieval evaluation:
  1. Single-Doc FB150 sub-queries (150 questions) via backend/app/modules/query_router/decomposer.py
  2. Multi-Doc Gold v2 plans (200 questions) via backend/app/modules/query_router/planner.py
  3. Independent 3-run stability sample (runs 2 & 3; run 1 comes from snapshots above) on:
     - 30 stratified FB150 questions (10 per question_type, seed=20261130)
     - 30 stratified Gold v2 test questions (seed=20261130)

Hard spending cap (--cap, default 1.00 USD at peak DeepSeek pricing). Resumable.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
VERSIONS = HERE.parent
sys.path.insert(0, str(VERSIONS))

from _shared.datasets import BACKEND_DIR, SNAPSHOTS_DIR, load_catalog_v2, load_fb150, load_gold_v2, nd, sha256_text
from _shared.manifest import git_commit

PEAK = {"miss": 0.30e-6, "hit": 0.006e-6, "out": 1.20e-6}
STABILITY_SEED = 20261130


def usd_peak(usage: Dict[str, int]) -> float:
    return (
        usage.get("prompt_cache_hit_tokens", 0) * PEAK["hit"]
        + usage.get("prompt_cache_miss_tokens", 0) * PEAK["miss"]
        + usage.get("completion_tokens", 0) * PEAK["out"]
    )


def now_iso() -> str:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).isoformat(timespec="seconds")


def stratified_sample_fb150(fb_rows: List[Dict[str, Any]], n: int = 30, seed: int = STABILITY_SEED) -> List[str]:
    rng = random.Random(seed)
    by_type: Dict[str, List[str]] = defaultdict(list)
    for r in fb_rows:
        by_type[r.get("question_type") or "other"].append(r["financebench_id"])
    chosen: List[str] = []
    types = sorted(by_type)
    per = n // len(types)
    for t in types:
        pool = sorted(by_type[t])
        rng.shuffle(pool)
        chosen.extend(pool[:per])
    return sorted(chosen)[:n]


def stratified_sample_gold_v2_test(v2_rows: List[Dict[str, Any]], n: int = 30, seed: int = STABILITY_SEED) -> List[str]:
    """Stratified random sample of `n` scored test questions from Gold v2."""
    rng = random.Random(seed)
    test_scored = [
        r for r in v2_rows
        if r["provenance"]["split"] == "test" and any("evidence_page_num" in e for e in (r.get("evidence") or []))
    ]
    by_struct: Dict[str, List[str]] = defaultdict(list)
    for r in test_scored:
        by_struct[r.get("structure") or "other"].append(r["financebench_id"])
    chosen: List[str] = []
    # Proportional allocation with at least 1 per non-empty structure
    total = len(test_scored)
    remainders: List[str] = []
    for st in sorted(by_struct):
        pool = sorted(by_struct[st])
        rng.shuffle(pool)
        take = max(1, round(n * len(pool) / total))
        take = min(take, len(pool))
        chosen.extend(pool[:take])
        remainders.extend(pool[take:])
    rng.shuffle(remainders)
    if len(chosen) > n:
        rng.shuffle(chosen)
        chosen = chosen[:n]
    elif len(chosen) < n:
        chosen.extend(remainders[: n - len(chosen)])
    return sorted(chosen)


def build_catalog_entries(workspace: List[str], catalog: Dict[str, Dict[str, Any]]):
    from app.modules.query_router.planner import CatalogEntry

    out = []
    for doc in workspace:
        entry = catalog[nd(doc)]
        m = entry.get("meta") or {}
        fy = m.get("fiscal_year")
        fq = m.get("fiscal_quarter")
        period = f"FY{fy}" + (f" Q{fq}" if fq else "") if fy else ""
        out.append(
            CatalogEntry(
                nd(doc),
                m.get("company_name") or "",
                m.get("report_type") or "",
                period,
                f"{entry['doc']}.pdf",
                m.get("period_end") or "",
            )
        )
    return out


async def run_all(args: argparse.Namespace) -> None:
    os.chdir(BACKEND_DIR)
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from app.core.config import settings
    from app.modules.generation.llm_client import REQUEST_USAGE
    from app.modules.query_router import decomposer, planner

    SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    fb_path = SNAPSHOTS_DIR / "fb150_subqueries.json"
    v2_path = SNAPSHOTS_DIR / "gold_v2_plans.json"
    stab_path = SNAPSHOTS_DIR / "stability_llm_runs.json"

    fb_rows = load_fb150()
    v2_rows = load_gold_v2()
    catalog = load_catalog_v2()

    fb_data = json.loads(fb_path.read_text(encoding="utf-8")) if fb_path.exists() else {
        "meta": {
            "backend_git_commit": git_commit(),
            "model": settings.DEFAULT_LLM_MODEL,
            "subquery_count": settings.SUBQUERY_COUNT,
            "prompt_sha256": sha256_text(decomposer.SYSTEM + "\n" + decomposer.PROMPT),
            "created_at": now_iso(),
        },
        "items": {},
        "failed": {},
    }
    v2_data = json.loads(v2_path.read_text(encoding="utf-8")) if v2_path.exists() else {
        "meta": {
            "backend_git_commit": git_commit(),
            "model": settings.DEFAULT_LLM_MODEL,
            "prompt_sha256": sha256_text(planner.SYSTEM + "\n" + planner.PROMPT),
            "created_at": now_iso(),
        },
        "plans": {},
        "failed": {},
    }
    stab_fb_ids = stratified_sample_fb150(fb_rows, n=args.stability_n, seed=STABILITY_SEED)
    stab_v2_ids = stratified_sample_gold_v2_test(v2_rows, n=args.stability_n, seed=STABILITY_SEED)
    stab_data = json.loads(stab_path.read_text(encoding="utf-8")) if stab_path.exists() else {
        "meta": {
            "seed": STABILITY_SEED,
            "n_each": args.stability_n,
            "backend_git_commit": git_commit(),
            "model": settings.DEFAULT_LLM_MODEL,
            "fb150_sample_ids": stab_fb_ids,
            "gold_v2_test_sample_ids": stab_v2_ids,
            "created_at": now_iso(),
        },
        "fb150_runs": {"run_2": {}, "run_3": {}},
        "gold_v2_runs": {"run_2": {}, "run_3": {}},
    }

    def total_spent() -> float:
        s = sum(v.get("usd_peak", 0.0) for v in fb_data["items"].values())
        s += sum(v.get("usd_peak", 0.0) for v in v2_data["plans"].values())
        for run_d in stab_data["fb150_runs"].values():
            s += sum(v.get("usd_peak", 0.0) for v in run_d.values())
        for run_d in stab_data["gold_v2_runs"].values():
            s += sum(v.get("usd_peak", 0.0) for v in run_d.values())
        return s

    spent = total_spent()
    print(f"[INIT] Already spent: ${spent:.4f} / cap ${args.cap:.2f} | model={settings.DEFAULT_LLM_MODEL}", flush=True)
    sem = asyncio.Semaphore(args.workers)
    lock = asyncio.Lock()

    # --- 1) FB150 sub-queries ---
    if not args.skip_fb150:
        todo_fb = [r for r in fb_rows if r["financebench_id"] not in fb_data["items"]]
        print(f"\n[1/3] FB150 decomposer: {len(fb_data['items'])}/150 done, {len(todo_fb)} to call", flush=True)

        async def do_fb(r: Dict[str, Any], target_dict: Dict[str, Any], save_fn, label: str) -> None:
            nonlocal spent
            qid = r["financebench_id"]
            async with sem:
                if spent >= args.cap:
                    return
                decomposer._cache.clear()
                usage, t0 = Counter(), time.perf_counter()
                tok = REQUEST_USAGE.set(usage)
                try:
                    search_q, subqs = await decomposer.decompose_query(r["question"])
                finally:
                    REQUEST_USAGE.reset(tok)
                cost = usd_peak(usage)
                async with lock:
                    spent += cost
                    if usage.get("calls", 0) == 0:
                        if label == "main":
                            fb_data["failed"][qid] = "no_call"
                    else:
                        if label == "main":
                            fb_data["failed"].pop(qid, None)
                        target_dict[qid] = {
                            "search_query": search_q,
                            "queries": list(subqs),
                            "calls": usage.get("calls", 0),
                            "usage": dict(usage),
                            "usd_peak": round(cost, 6),
                            "sec": round(time.perf_counter() - t0, 2),
                        }
                    save_fn()
                    n = len(target_dict)
                    if n % 25 == 0 or n == len(fb_rows):
                        print(f"  [FB150 {label}] {n} done | spent=${spent:.4f}", flush=True)

        save_fb = lambda: fb_path.write_text(json.dumps(fb_data, indent=1, ensure_ascii=False), encoding="utf-8")
        await asyncio.gather(*(do_fb(r, fb_data["items"], save_fb, "main") for r in todo_fb))
        fb_data["meta"]["updated_at"] = now_iso()
        fb_data["meta"]["total_usd_peak"] = round(sum(v.get("usd_peak", 0.0) for v in fb_data["items"].values()), 4)
        save_fb()
        print(f"  [FB150 main DONE] {len(fb_data['items'])}/150, failed={len(fb_data['failed'])}, cost=${fb_data['meta']['total_usd_peak']:.4f}", flush=True)

    # --- 2) Gold v2 plans ---
    if not args.skip_gold_v2:
        todo_v2 = [r for r in v2_rows if r["financebench_id"] not in v2_data["plans"]]
        print(f"\n[2/3] Gold v2 planner: {len(v2_data['plans'])}/200 done, {len(todo_v2)} to call", flush=True)

        async def do_v2(r: Dict[str, Any], target_dict: Dict[str, Any], save_fn, label: str) -> None:
            nonlocal spent
            qid = r["financebench_id"]
            async with sem:
                if spent >= args.cap:
                    return
                planner._cache.clear()
                usage, t0 = Counter(), time.perf_counter()
                tok = REQUEST_USAGE.set(usage)
                err_msg = ""
                plan_items = []
                try:
                    plan_items = await planner.plan_multi_doc(r["question"], build_catalog_entries(r["workspace"], catalog))
                except Exception as exc:
                    err_msg = f"{type(exc).__name__}: {exc}"
                finally:
                    REQUEST_USAGE.reset(tok)
                cost = usd_peak(usage)
                async with lock:
                    spent += cost
                    if err_msg or usage.get("calls", 0) == 0:
                        if label == "main":
                            v2_data["failed"][qid] = err_msg or "no_call"
                    else:
                        if label == "main":
                            v2_data["failed"].pop(qid, None)
                        target_dict[qid] = {
                            "plan": [{"query": p.query, "docs": list(p.document_ids)} for p in plan_items],
                            "calls": usage.get("calls", 0),
                            "usage": dict(usage),
                            "usd_peak": round(cost, 6),
                            "sec": round(time.perf_counter() - t0, 2),
                        }
                    save_fn()
                    n = len(target_dict)
                    if n % 25 == 0 or n == len(v2_rows):
                        print(f"  [Gold v2 {label}] {n} done | spent=${spent:.4f}", flush=True)

        save_v2 = lambda: v2_path.write_text(json.dumps(v2_data, indent=1, ensure_ascii=False), encoding="utf-8")
        await asyncio.gather(*(do_v2(r, v2_data["plans"], save_v2, "main") for r in todo_v2))
        v2_data["meta"]["updated_at"] = now_iso()
        v2_data["meta"]["total_usd_peak"] = round(sum(v.get("usd_peak", 0.0) for v in v2_data["plans"].values()), 4)
        save_v2()
        empty_cnt = sum(1 for v in v2_data["plans"].values() if not v["plan"])
        print(f"  [Gold v2 main DONE] {len(v2_data['plans'])}/200 ({empty_cnt} empty), failed={len(v2_data['failed'])}, cost=${v2_data['meta']['total_usd_peak']:.4f}", flush=True)

    # --- 3) Stability runs 2 & 3 (independent LLM calls on stratified 30+30 sample) ---
    if not args.skip_stability:
        fb_by_id = {r["financebench_id"]: r for r in fb_rows}
        v2_by_id = {r["financebench_id"]: r for r in v2_rows}
        save_stab = lambda: stab_path.write_text(json.dumps(stab_data, indent=1, ensure_ascii=False), encoding="utf-8")

        print(f"\n[3/3] Stability extra runs (run_2 & run_3 on {len(stab_fb_ids)} FB150 + {len(stab_v2_ids)} Gold v2 test)", flush=True)
        for run_key in ("run_2", "run_3"):
            fb_target = stab_data["fb150_runs"].setdefault(run_key, {})
            todo_sfb = [fb_by_id[i] for i in stab_fb_ids if i not in fb_target]
            if todo_sfb:
                async def _sfb(r):
                    nonlocal spent
                    qid = r["financebench_id"]
                    async with sem:
                        if spent >= args.cap:
                            return
                        decomposer._cache.clear()
                        usage, t0 = Counter(), time.perf_counter()
                        tok = REQUEST_USAGE.set(usage)
                        try:
                            sq, subqs = await decomposer.decompose_query(r["question"])
                        finally:
                            REQUEST_USAGE.reset(tok)
                        cost = usd_peak(usage)
                        async with lock:
                            spent += cost
                            if usage.get("calls", 0) > 0:
                                fb_target[qid] = {"search_query": sq, "queries": list(subqs), "usage": dict(usage), "usd_peak": round(cost, 6), "sec": round(time.perf_counter() - t0, 2)}
                            save_stab()
                await asyncio.gather(*(_sfb(r) for r in todo_sfb))
            print(f"  [Stability FB150 {run_key}] {len(fb_target)}/{len(stab_fb_ids)} | spent=${spent:.4f}", flush=True)

            v2_target = stab_data["gold_v2_runs"].setdefault(run_key, {})
            todo_sv2 = [v2_by_id[i] for i in stab_v2_ids if i not in v2_target]
            if todo_sv2:
                async def _sv2(r):
                    nonlocal spent
                    qid = r["financebench_id"]
                    async with sem:
                        if spent >= args.cap:
                            return
                        planner._cache.clear()
                        usage, t0 = Counter(), time.perf_counter()
                        tok = REQUEST_USAGE.set(usage)
                        try:
                            plan_items = await planner.plan_multi_doc(r["question"], build_catalog_entries(r["workspace"], catalog))
                        except Exception:
                            plan_items = None
                        finally:
                            REQUEST_USAGE.reset(tok)
                        cost = usd_peak(usage)
                        async with lock:
                            spent += cost
                            if plan_items is not None and usage.get("calls", 0) > 0:
                                v2_target[qid] = {"plan": [{"query": p.query, "docs": list(p.document_ids)} for p in plan_items], "usage": dict(usage), "usd_peak": round(cost, 6), "sec": round(time.perf_counter() - t0, 2)}
                            save_stab()
                await asyncio.gather(*(_sv2(r) for r in todo_sv2))
            print(f"  [Stability Gold v2 {run_key}] {len(v2_target)}/{len(stab_v2_ids)} | spent=${spent:.4f}", flush=True)

        stab_data["meta"]["updated_at"] = now_iso()
        stab_data["meta"]["total_usd_peak"] = round(
            sum(v.get("usd_peak", 0.0) for d in stab_data["fb150_runs"].values() for v in d.values())
            + sum(v.get("usd_peak", 0.0) for d in stab_data["gold_v2_runs"].values() for v in d.values()),
            4,
        )
        save_stab()

    print(f"\n[ALL LLM SNAPSHOTS COMPLETE] Total spent=${total_spent():.4f} (cap=${args.cap:.2f})", flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap", type=float, default=1.00, help="Hard USD spending cap at peak DeepSeek pricing")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stability-n", type=int, default=30)
    ap.add_argument("--skip-fb150", action="store_true")
    ap.add_argument("--skip-gold-v2", action="store_true")
    ap.add_argument("--skip-stability", action="store_true")
    asyncio.run(run_all(ap.parse_args()))


if __name__ == "__main__":
    main()
