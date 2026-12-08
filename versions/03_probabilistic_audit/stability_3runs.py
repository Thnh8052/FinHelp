"""Phase 4/5: Probabilistic stability audit across 3 independent DeepSeek LLM runs.

Evaluates the final retrieval pipelines on stratified random samples (seed=20261130):
  - Single-Doc v3_chandra_final (R2 & R3f) on 30 FB150 questions (10 per question_type)
  - Multi-Doc  v4_winrank10_chandra on 30 Gold v2 test questions (independent companies)

Run 1 comes from main snapshots (fb150_subqueries.json / gold_v2_plans.json);
Runs 2 & 3 come from snapshots/stability_llm_runs.json (generated in Phase 3).

Supports:
  --mode replay : 0 GPU, 0 API (loads query vectors & Qwen scores from _shared/snapshots/)
  --mode live   : embeds new run_2/run_3 queries & scores new Qwen3 pairs via REMOTE_GPU_URL
                  (use --save-snapshot to persist into _shared/snapshots/ for future replay)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import pickle
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

HERE = Path(__file__).resolve().parent
VERSIONS_DIR = HERE.parent
SINGLE_DIR = VERSIONS_DIR / "01_single_doc"
MULTI_DIR = VERSIONS_DIR / "02_multi_doc"
for p in (VERSIONS_DIR, SINGLE_DIR, MULTI_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from _shared.datasets import EMB_AUDIT_DIR, SNAPSHOTS_DIR, load_audit_chunks, load_fb150, load_l2_dense
from _shared.gpu_client import QwenScoreStore, RemoteGPUClient, load_remote_gpu_url
from _shared.metrics import eval_fb150_rankings
from _single_common import rerank_fb150_stage, rrf_orders_weighted
from _multi_common import run_multidoc_version_async

OUT_DIR = HERE / "results"


def _jaccard_mean(sets_per_run: Sequence[set]) -> float:
    vals = []
    for i in range(len(sets_per_run)):
        for j in range(i + 1, len(sets_per_run)):
            u = sets_per_run[i] | sets_per_run[j]
            vals.append(len(sets_per_run[i] & sets_per_run[j]) / len(u) if u else 1.0)
    return float(np.mean(vals)) if vals else 1.0


def _summarize_3runs(
    per_run_rows: Dict[str, List[Dict[str, Any]]],
    metric_fns: Dict[str, Any],
    chunk_key: str,
) -> Dict[str, Any]:
    runs = sorted(per_run_rows.keys())
    by_run_id = {rk: {r["id"]: r for r in rows} for rk, rows in per_run_rows.items()}
    qids = [r["id"] for r in per_run_rows[runs[0]]]

    metric_stats: Dict[str, Any] = {}
    for mname, fn in metric_fns.items():
        scores = [round(100.0 * float(np.mean([bool(fn(by_run_id[rk][q])) for q in qids])), 2) for rk in runs]
        agree = always_pass = always_fail = flips = 0
        flip_ids: List[str] = []
        for q in qids:
            vals = [bool(fn(by_run_id[rk][q])) for rk in runs]
            if all(vals):
                agree += 1
                always_pass += 1
            elif not any(vals):
                agree += 1
                always_fail += 1
            else:
                flips += 1
                flip_ids.append(q)
        metric_stats[mname] = {
            "runs_pct": dict(zip(runs, scores)),
            "mean_pct": round(float(np.mean(scores)), 2),
            "std_pct": round(float(np.std(scores, ddof=0)), 2),
            "min_pct": min(scores),
            "max_pct": max(scores),
            "agreement_3of3_cnt": f"{agree}/{len(qids)}",
            "agreement_3of3_pct": round(100.0 * agree / len(qids), 2),
            "always_pass": always_pass,
            "always_fail": always_fail,
            "flips": flips,
            "flip_ids": flip_ids,
        }

    jaccards = [_jaccard_mean([set(by_run_id[rk][q][chunk_key]) for rk in runs]) for q in qids]
    return {
        "n_questions": len(qids),
        "mean_chunk_jaccard": round(float(np.mean(jaccards)), 4),
        "metrics": metric_stats,
    }


def eval_single_stability(
    stab_data: Dict[str, Any],
    *,
    mode: str,
    client: RemoteGPUClient | None,
    save_snapshot: bool,
) -> Dict[str, Any]:
    fb_all = load_fb150()
    fb_by_id = {q["financebench_id"]: q for q in fb_all}
    sample_ids = stab_data["meta"]["fb150_sample_ids"]
    gold = [fb_by_id[i] for i in sample_ids]

    chunks = load_audit_chunks("st1024_chandra", "eval_84")
    dense_mat, emb_ids = load_l2_dense(EMB_AUDIT_DIR / "st1024_chandra" / "eval_84")
    assert emb_ids == [c["chunk_id"] for c in chunks]

    main_subq = json.loads((SNAPSHOTS_DIR / "fb150_subqueries.json").read_text(encoding="utf-8"))["items"]
    run_sources = {
        "run_1": main_subq,
        "run_2": stab_data["fb150_runs"]["run_2"],
        "run_3": stab_data["fb150_runs"]["run_3"],
    }

    # Load / embed query & sub-query vectors into SNAPSHOTS_DIR / query_vectors_stability.pkl
    qv_main_path = SNAPSHOTS_DIR / "query_vectors_fb150.pkl"
    qv_stab_path = SNAPSHOTS_DIR / "query_vectors_stability.pkl"
    vec_cache: Dict[str, np.ndarray] = {}
    if qv_main_path.exists():
        p = pickle.loads(qv_main_path.read_bytes())
        for qid, dv in zip(p["qids"], p["dense"]):
            vec_cache[fb_by_id[qid]["question"]] = dv.astype(np.float32)
        for qid, sub in p["sub"].items():
            for t, dv in zip(sub["texts"], sub["dense"]):
                vec_cache[t] = dv.astype(np.float32)
    if qv_stab_path.exists():
        vec_cache.update(pickle.loads(qv_stab_path.read_bytes()))

    needed_texts: List[str] = [g["question"] for g in gold]
    for rk, src in run_sources.items():
        for qid in sample_ids:
            needed_texts.extend(list(src[qid]["queries"])[:3])
    todo = list(dict.fromkeys(t for t in needed_texts if t and t not in vec_cache))
    if todo:
        if mode == "replay":
            raise RuntimeError(f"Missing {len(todo)} stability FB150 query vectors in {qv_stab_path}. Run --mode live --save-snapshot first.")
        assert client is not None
        vecs = client.embed(todo, max_length=512, batch_size=32)
        for t, v in zip(todo, vecs):
            vec_cache[t] = v.astype(np.float32)

    q_mat = np.stack([vec_cache[g["question"]] for g in gold], axis=0)
    qwen_path = SNAPSHOTS_DIR / "qwen_scores_fb150.jsonl"
    qwen_store = QwenScoreStore(qwen_path, mode=mode, client=client)

    per_run_r2: Dict[str, List[Dict[str, Any]]] = {}
    per_run_r3f: Dict[str, List[Dict[str, Any]]] = {}
    used_pairs: List[Tuple[str, str]] = []

    for rk, src in run_sources.items():
        sub_map = {}
        for qid in sample_ids:
            qs = list(src[qid]["queries"])[:3]
            sub_map[qid] = {
                "texts": qs,
                "dense": np.stack([vec_cache[t] for t in qs], axis=0) if qs else np.zeros((0, 1024), dtype=np.float32),
            }
        r2_ord = rrf_orders_weighted(dense_mat, chunks, q_mat, sub_map, gold, store="single", top_n=200)
        _, r3f_ord, _, pairs = rerank_fb150_stage(r2_ord, chunks, gold, qwen_store, pool=20)
        used_pairs.extend(pairs)
        _, rows_r2 = eval_fb150_rankings(r2_ord, chunks, gold, primary_k=6)
        _, rows_r3f = eval_fb150_rankings(r3f_ord, chunks, gold, primary_k=6)
        per_run_r2[rk] = rows_r2
        per_run_r3f[rk] = rows_r3f

    if mode == "live" and save_snapshot:
        used_texts = set(needed_texts)
        to_save = {t: vec_cache[t] for t in used_texts if t in vec_cache}
        qv_stab_path.write_bytes(pickle.dumps(to_save, protocol=pickle.HIGHEST_PROTOCOL))
        qwen_store.save_subset(used_pairs, qwen_path)

    return {
        "sample_ids": sample_ids,
        "R2": _summarize_3runs(per_run_r2, {"strict_R@6": lambda r: r["strict_R6"], "compl@6": lambda r: r["compl6"]}, "top_chunk_ids"),
        "R3f": _summarize_3runs(per_run_r3f, {"strict_R@6": lambda r: r["strict_R6"], "compl@6": lambda r: r["compl6"], "ctx_union_50": lambda r: r["ctx_union_50"]}, "top_chunk_ids"),
    }


async def eval_multi_stability(
    stab_data: Dict[str, Any],
    *,
    mode: str,
    remote_url: str,
    save_snapshot: bool,
) -> Dict[str, Any]:
    sample_ids = stab_data["meta"]["gold_v2_test_sample_ids"]
    main_plans_path = SNAPSHOTS_DIR / "gold_v2_plans.json"
    stab_path = SNAPSHOTS_DIR / "stability_llm_runs.json"

    per_run_rows: Dict[str, List[Dict[str, Any]]] = {}
    run_specs = [
        ("run_1", main_plans_path, lambda d: d["plans"]),
        ("run_2", stab_path, lambda d: d["gold_v2_runs"]["run_2"]),
        ("run_3", stab_path, lambda d: d["gold_v2_runs"]["run_3"]),
    ]
    for rk, ppath, selector in run_specs:
        res = await run_multidoc_version_async(
            version_dir=None,
            version_id=f"v4_stability_{rk}",
            variant="v4_winrank10_chandra",
            chunk_method="st1024_chandra",
            mode=mode,
            remote_url=remote_url,
            save_snapshot=save_snapshot,
            plans_path=ppath,
            plan_selector=selector,
            question_ids=sample_ids,
            seed_caches=True,
        )
        per_run_rows[rk] = res["per_question"]["per_question.jsonl"]

    return {
        "sample_ids": sample_ids,
        "v4_winrank10_chandra": _summarize_3runs(
            per_run_rows,
            {
                "page_compl": lambda r: r["page"]["comp"],
                "strict_compl": lambda r: r["strict"]["comp"],
                "ctx_slot": lambda r: r["context_cov"]["slot_anypage_compl"],
            },
            "chunks",
        ),
    }


def render_markdown(report: Dict[str, Any]) -> str:
    s3 = report["single_doc"]["R3f"]
    m4 = report["multi_doc"]["v4_winrank10_chandra"]
    lines = [
        "# Đánh Giá Độ Ổn Định Xác Suất (3 Lần Gọi LLM Độc Lập)",
        "",
        f"- **Seed lấy mẫu phân tầng:** `{report['seed']}` (`deepseek-flash`, 3 lượt gọi độc lập không dùng cache giữa các lượt).",
        f"- **Nhánh 1 (Single-Doc `v3_chandra_final`):** {s3['n_questions']} câu FB150 (10 câu / loại câu hỏi), Mean Chunk Jaccard giữa 3 lượt = **{s3['mean_chunk_jaccard']:.4f}**.",
        f"- **Nhánh 2 (Multi-Doc `v4_winrank10_chandra`):** {m4['n_questions']} câu tập `test` Gold v2, Mean Chunk Jaccard giữa 3 lượt = **{m4['mean_chunk_jaccard']:.4f}**.",
        "",
        "| Nhánh & Version | Chỉ số | Run 1 | Run 2 | Run 3 | Mean ± Std | Min–Max | Đồng thuận 3/3 | Dao động (Flip) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for track_lbl, block in (("Single-Doc `v3/R3f`", s3), ("Single-Doc `v3/R2`", report["single_doc"]["R2"]), ("Multi-Doc `v4`", m4)):
        for mname, d in block["metrics"].items():
            r = d["runs_pct"]
            lines.append(
                f"| {track_lbl} | `{mname}` | {r['run_1']:.2f}% | {r['run_2']:.2f}% | {r['run_3']:.2f}% | "
                f"**{d['mean_pct']:.2f}% ± {d['std_pct']:.2f}%** | {d['min_pct']:.2f}–{d['max_pct']:.2f}% | "
                f"{d['agreement_3of3_cnt']} ({d['agreement_3of3_pct']:.1f}%) | {d['flips']} câu |"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("replay", "live"), default="replay")
    ap.add_argument("--url", default="")
    ap.add_argument("--save-snapshot", action="store_true")
    args = ap.parse_args()

    stab_path = SNAPSHOTS_DIR / "stability_llm_runs.json"
    stab_data = json.loads(stab_path.read_text(encoding="utf-8"))
    client = RemoteGPUClient(load_remote_gpu_url(args.url)) if args.mode == "live" else None

    single_rep = eval_single_stability(stab_data, mode=args.mode, client=client, save_snapshot=args.save_snapshot)
    multi_rep = asyncio.run(eval_multi_stability(stab_data, mode=args.mode, remote_url=args.url, save_snapshot=args.save_snapshot))

    report = {
        "seed": stab_data["meta"]["seed"],
        "mode": args.mode,
        "single_doc": single_rep,
        "multi_doc": multi_rep,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "stability_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT_DIR / "stability_report.md").write_text(render_markdown(report), encoding="utf-8")
    print(f"[SAVED] {OUT_DIR / 'stability_report.md'}", flush=True)


if __name__ == "__main__":
    main()
