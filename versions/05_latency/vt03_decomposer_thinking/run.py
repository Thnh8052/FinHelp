"""VT-03: the single-doc decomposer with thinking ON (production) vs OFF, one factor only.

Rule written before the run (owner approved 07/12/2026):
  1. compl@6 (strict, store single, stage R3f) of OFF loses at most 2 of 150 questions net against ON; every lost question is read.
  2. decomposer median seconds drop by at least 1 s.
  3. Vietnamese: 20 real Vietnamese questions, no translation with a wrong company, year or metric (read by hand).
Both arms are run fresh and interleaved per question (the decomposer is not deterministic, NP-41), with the production
backend code (backend/ of this checkout); OFF only wraps decomposer.chat_completion with thinking=False. The R3f search is the
one of versions/01_single_doc (st1024_chandra, BGE-M3, Qwen3 pool 20, RRF), scored by the same eval_fb150_rankings.

Phases (each saves its output and can be run alone):
  --phase decompose  : 2 x 150 decomposer calls -> results/subq_on.json, results/subq_off.json
  --phase retrieve   : embeds sub-queries + reranks on the GPU worker (--url) -> results/per_question_{on,off}.jsonl, metrics.json
  --phase vi         : 2 x 20 decomposer calls on Vietnamese questions -> results/vi_check.json
  --limit N          : only the first N questions (dry run)
"""
from __future__ import annotations

import argparse
import asyncio
import functools
import json
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS_DIR = HERE.parent.parent
sys.path.insert(0, str(VERSIONS_DIR))
sys.path.insert(0, str(VERSIONS_DIR / "01_single_doc"))

from _shared.datasets import BACKEND_DIR, SNAPSHOTS_DIR, load_fb150  # noqa: E402
from _shared.generate_llm_snapshots import usd_peak  # noqa: E402
from _shared.manifest import git_commit  # noqa: E402

RES = HERE / "results"
ARMS = ("on", "off")

VI_QUESTIONS = [
    "Doanh thu thuần của Costco năm 2015 là bao nhiêu?",
    "Lợi nhuận ròng của Amazon năm 2018 là bao nhiêu?",
    "So sánh tỷ suất lợi nhuận gộp của Costco năm 2020 và 2015.",
    "Dòng tiền từ hoạt động kinh doanh của 3M năm 2022 là bao nhiêu?",
    "Chi phí vốn (capex) của Best Buy năm tài chính 2023 là bao nhiêu?",
    "Tỷ lệ thanh toán hiện hành của Adobe năm 2022 là bao nhiêu?",
    "Biên lợi nhuận hoạt động của Microsoft năm 2023 thay đổi thế nào so với năm 2022?",
    "Tổng nợ dài hạn của Boeing cuối năm 2022 là bao nhiêu?",
    "Pfizer chi bao nhiêu cho nghiên cứu và phát triển năm 2021?",
    "Cổ tức trên mỗi cổ phiếu của Coca-Cola năm 2022 là bao nhiêu?",
    "Doanh thu quý 3 năm tài chính 2023 của Costco tăng bao nhiêu phần trăm so với cùng kỳ?",
    "Hàng tồn kho của Walmart cuối năm tài chính 2023 là bao nhiêu?",
    "Tỷ suất sinh lời trên tài sản (ROA) của Nike năm 2022 là bao nhiêu?",
    "Số vòng quay hàng tồn kho của Costco năm 2020 là bao nhiêu?",
    "Amazon có bao nhiêu nhân viên vào cuối năm 2020?",
    "EPS pha loãng của PepsiCo năm 2022 là bao nhiêu?",
    "Khấu hao và phân bổ của Verizon năm 2021 là bao nhiêu?",
    "Tỷ lệ nợ trên vốn chủ sở hữu của AMD năm 2022 là bao nhiêu?",
    "Doanh thu theo khu vực địa lý của Apple năm 2023 gồm những gì?",
    "Lợi nhuận trước thuế của Johnson & Johnson năm 2022 là bao nhiêu?",
]


def setup_backend():
    os.chdir(BACKEND_DIR)  # backend settings read backend/.env (the API key); only the decomposer and llm_client are used
    sys.path.insert(0, str(BACKEND_DIR))
    from app.modules.generation import llm_client
    from app.modules.query_router import decomposer
    return llm_client, decomposer


async def call(llm_client, decomposer, question: str, arm: str, prod_cc):
    decomposer._cache.clear()
    decomposer.chat_completion = prod_cc if arm == "on" else functools.partial(prod_cc, thinking=False)
    usage, calls = Counter(), []
    tu, tc = llm_client.REQUEST_USAGE.set(usage), llm_client.REQUEST_CALLS.set(calls)
    t0 = time.perf_counter()
    try:
        search_q, subqs = await decomposer.decompose_query(question)
    finally:
        llm_client.REQUEST_USAGE.reset(tu)
        llm_client.REQUEST_CALLS.reset(tc)
        decomposer.chat_completion = prod_cc
    return {"search_query": search_q, "queries": list(subqs), "sec": round(time.perf_counter() - t0, 2),
            "status": calls[0]["status"] if calls else "no_call", "usage": dict(usage), "usd_peak": round(usd_peak(usage), 6)}


async def phase_decompose(limit: int) -> None:
    llm_client, decomposer = setup_backend()
    prod_cc = decomposer.chat_completion
    gold = load_fb150()[:limit]
    out = {arm: {"meta": {"arm": arm, "backend_git_commit": git_commit(), "created_at": time.strftime("%Y-%m-%d %H:%M:%S")}, "items": {}} for arm in ARMS}
    for i, g in enumerate(gold):
        order = ARMS if i % 2 == 0 else ARMS[::-1]  # interleaved: API load drifts over time
        for arm in order:
            out[arm]["items"][g["financebench_id"]] = await call(llm_client, decomposer, g["question"], arm, prod_cc)
        if (i + 1) % 25 == 0:
            print(f"  {i + 1}/{len(gold)} questions", flush=True)
    RES.mkdir(parents=True, exist_ok=True)
    for arm in ARMS:
        (RES / f"subq_{arm}.json").write_text(json.dumps(out[arm], indent=1, ensure_ascii=False), encoding="utf-8")
    summarize_calls(out)


def summarize_calls(out) -> None:
    for arm in ARMS:
        items = list(out[arm]["items"].values())
        secs = sorted(x["sec"] for x in items)
        comp = [x["usage"].get("completion_tokens", 0) for x in items]
        reas = [x["usage"].get("reasoning_tokens", 0) for x in items]
        empty = sum(1 for x in items if not x["queries"])
        print(f"{arm}: n {len(items)} | sec median {statistics.median(secs):.2f} p90 {secs[int(0.9 * (len(secs) - 1))]:.2f} max {secs[-1]:.2f} | "
              f"completion mean {statistics.mean(comp):.0f} reasoning mean {statistics.mean(reas):.0f} | no sub-queries {empty} | "
              f"usd {sum(x['usd_peak'] for x in items):.4f} | status {dict(Counter(x['status'] for x in items))}")


def phase_retrieve(url: str, limit: int) -> None:
    import numpy as np
    from _shared.datasets import EMB_AUDIT_DIR, load_audit_chunks
    from _shared.gpu_client import QwenScoreStore, RemoteGPUClient, load_or_rebuild_audit_dense, load_remote_gpu_url
    from _shared.metrics import eval_fb150_rankings
    from _single_common import ensure_fb150_query_vectors, rerank_fb150_stage, rrf_orders_weighted

    gold = load_fb150()
    chunks = load_audit_chunks("st1024_chandra", "eval_84")
    client = RemoteGPUClient(load_remote_gpu_url(url))
    dense_mat, _ = load_or_rebuild_audit_dense(EMB_AUDIT_DIR / "st1024_chandra" / "eval_84", chunks, client=client)
    seeds = (SNAPSHOTS_DIR / "qwen_scores_fb150.jsonl", VERSIONS_DIR / "_data" / "outputs" / "retrieval_audit" / "cache" / "fb150_qwen_scores.jsonl")
    qwen = QwenScoreStore(RES / "qwen_scores_vt03.jsonl", mode="live", client=client, seed_paths=seeds)
    metrics, rows_by_arm = {}, {}
    for arm in ARMS:
        snap = RES / f"subq_{arm}.json"
        data = json.loads(snap.read_text(encoding="utf-8"))
        # questions missing from a dry run keep production's snapshot sub-queries, but only the first `limit` are scored below
        base = json.loads((SNAPSHOTS_DIR / "fb150_subqueries.json").read_text(encoding="utf-8"))["items"]
        full = {"items": {g["financebench_id"]: data["items"].get(g["financebench_id"], base[g["financebench_id"]]) for g in gold}}
        merged = RES / f"_subq_{arm}_full.json"
        merged.write_text(json.dumps(full, ensure_ascii=False), encoding="utf-8")
        qp = ensure_fb150_query_vectors(gold, merged, RES / f"_qvec_{arm}.pkl", mode="live", client=client, force_live=True)
        r2 = rrf_orders_weighted(dense_mat, chunks, qp["dense"], qp["sub"], gold, store="single", top_n=200)
        _, r3f, stats, _ = rerank_fb150_stage(r2, chunks, gold, qwen, pool=20)
        summ, rows = eval_fb150_rankings(r3f[:limit] if limit < len(gold) else r3f, chunks, gold[:limit], primary_k=6)
        metrics[arm] = {"strict": summ["strict_metric"], "paper": summ["paper_metric"], "rerank": stats}
        rows_by_arm[arm] = rows
        with open(RES / f"per_question_{arm}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    qwen.save_subset(list(qwen.scores.keys()), RES / "qwen_scores_vt03.jsonl")  # a rerun scores nothing again
    (RES / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    key = "compl6"
    on = {r["id"]: bool(r[key]) for r in rows_by_arm["on"]}
    off = {r["id"]: bool(r[key]) for r in rows_by_arm["off"]}
    lost = [q for q in on if on[q] and not off[q]]
    gained = [q for q in on if off[q] and not on[q]]
    for arm in ARMS:
        print(f"{arm}: compl@6 {metrics[arm]['strict']['compl@6']:.2f} | strict R@6 {metrics[arm]['strict']['strict_R@6']:.2f}")
    print(f"per question ({key}): lost by OFF {len(lost)} {lost} | gained by OFF {len(gained)} {gained} | net {len(gained) - len(lost)}")
    print(f"rerank pairs scored live: {qwen.scored_live}")


async def phase_vi() -> None:
    llm_client, decomposer = setup_backend()
    prod_cc = decomposer.chat_completion
    rows = []
    for i, q in enumerate(VI_QUESTIONS):
        row = {"question": q}
        for arm in (ARMS if i % 2 == 0 else ARMS[::-1]):
            row[arm] = await call(llm_client, decomposer, q, arm, prod_cc)
        rows.append(row)
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "vi_check.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    summarize_calls({arm: {"items": {str(i): r[arm] for i, r in enumerate(rows)}} for arm in ARMS})


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=("decompose", "retrieve", "vi"), required=True)
    ap.add_argument("--url", default="")
    ap.add_argument("--limit", type=int, default=150)
    a = ap.parse_args()
    if a.phase == "decompose":
        asyncio.run(phase_decompose(a.limit))
    elif a.phase == "retrieve":
        phase_retrieve(a.url, a.limit)
    else:
        asyncio.run(phase_vi())


if __name__ == "__main__":
    main()
