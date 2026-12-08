"""Single-Doc v1: Docling Raw Ablation Ladder (L1 -> L2 -> L3) with Paper Metric + Strict Metric.

- L1 & L2 run locally on RTX 3050 Ti (bge-base-en-v1.5).
- L3 embeds sliding 1024/128 chunks with BGE-M3 via REMOTE_GPU_URL in --mode live, or loads saved dense.npy in --mode replay.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

HERE = Path(__file__).resolve().parent
SINGLE_DIR = HERE.parent
VERSIONS_DIR = SINGLE_DIR.parent
sys.path.insert(0, str(VERSIONS_DIR))
sys.path.insert(0, str(SINGLE_DIR))

from _shared.datasets import DOCLING_RAW_84, FB150_GOLD, SNAPSHOTS_DIR, load_fb150, load_l2_dense, sha256_file
from _shared.gpu_client import RemoteGPUClient, load_remote_gpu_url
from _shared.manifest import write_manifest
from _shared.runlog import RunLog, log_fb150_summary, log_single_stages
from _shared.metrics import eval_fb150_rankings
from _single_common import (
    build_fixed_tok_chunks,
    build_sliding_bge_chunks,
    dense_retrieve_orders,
    embed_bge_base_cached,
)


def embed_bgem3_resumable(
    chunks: List[Dict[str, Any]],
    out_dir: Path,
    client: RemoteGPUClient,
    *,
    tag: str = "BGE-M3",
    max_length: int = 1280,
    batch_size: int = 32,
    shard_size: int = 1000,
    force: bool = False,
) -> np.ndarray:
    emb_path = out_dir / "dense.npy"
    ids_path = out_dir / "chunk_ids.json"
    cids = [c["chunk_id"] for c in chunks]
    if not force and emb_path.exists() and ids_path.exists():
        if json.loads(ids_path.read_text(encoding="utf-8")) == cids:
            mat, _ = load_l2_dense(out_dir)
            return mat

    out_dir.mkdir(parents=True, exist_ok=True)
    texts = [c["text"] for c in chunks]
    parts: List[np.ndarray] = []
    t0 = time.perf_counter()
    for s0 in range(0, len(texts), shard_size):
        s1 = min(s0 + shard_size, len(texts))
        sf = out_dir / f"shard_{s0:06d}.npy"
        if not force and sf.exists():
            arr = np.load(sf)
            if len(arr) == s1 - s0:
                parts.append(arr)
                continue
        arr = client.embed(texts[s0:s1], max_length=max_length, batch_size=batch_size).astype(np.float16)
        np.save(sf, arr)
        parts.append(arr)
        print(f"  [{tag}] {s1:,}/{len(texts):,} ({100*s1/len(texts):.1f}%) elapsed={time.perf_counter()-t0:.1f}s", flush=True)
    full = np.concatenate(parts, axis=0)
    np.save(emb_path, full)
    ids_path.write_text(json.dumps(cids, ensure_ascii=False), encoding="utf-8")
    for sf in out_dir.glob("shard_*.npy"):
        sf.unlink()
    mat, _ = load_l2_dense(out_dir)
    return mat


LOG = None


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("replay", "live"), default="replay")
    ap.add_argument("--only", nargs="*", choices=("L1", "L1b", "L2", "L3"), default=["L1", "L1b", "L2", "L3"])
    ap.add_argument("--url", default="")
    ap.add_argument("--force-rebuild", action="store_true")
    args = ap.parse_args()
    global LOG
    with RunLog(HERE / "results" / "run.log", "single_v1_docling_sliding", args.mode) as LOG:
        LOG.config({**json.loads((HERE / "config.json").read_text(encoding="utf-8")), "variants run": args.only})
        LOG.inputs({"gold": FB150_GOLD, "Docling raw pages": DOCLING_RAW_84, "work folder (chunks, embeddings)": HERE / "work"})
        _run(args)


def _run(args) -> None:
    gold = load_fb150()
    work = HERE / "work"
    out_dir = HERE / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))

    metrics_path = out_dir / "metrics.json"
    results_out: Dict[str, Any] = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {"version_id": cfg["version_id"], "variants": {}}

    # Build/load chunks (deterministic CPU)
    def get_chunks(name: str, fn):
        p = work / f"chunks_{name}.jsonl"
        if p.exists() and not args.force_rebuild:
            return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
        ch = fn()
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            for c in ch:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
        return ch

    q_texts = [g["question"] for g in gold]
    q_ids = [g["financebench_id"] for g in gold]

    if "L1" in args.only or "L2" in args.only:
        q_bgebase = embed_bge_base_cached(q_texts, q_ids, work / "emb_queries_bgebase", force=args.force_rebuild)

    if "L1" in args.only or "L1b" in args.only:
        ch_l1 = get_chunks("L1_docraw_tok256", lambda: build_fixed_tok_chunks(DOCLING_RAW_84, size=256, prefix="dr_tok256"))

    if "L1" in args.only:
        d_l1 = embed_bge_base_cached([c["text"] for c in ch_l1], [c["chunk_id"] for c in ch_l1], work / "emb_L1_bgebase", force=args.force_rebuild)
        _eval_and_store("L1_docraw_tok256_bgebase", ch_l1, d_l1, q_bgebase, gold, results_out, out_dir)

    if "L2" in args.only or "L3" in args.only:
        ch_s1024 = get_chunks("L23_docraw_s1024", lambda: build_sliding_bge_chunks(DOCLING_RAW_84, size=1024, overlap=128, prefix="dr_s1024"))

    if "L2" in args.only:
        d_l2 = embed_bge_base_cached([c["text"] for c in ch_s1024], [c["chunk_id"] for c in ch_s1024], work / "emb_L2_bgebase", force=args.force_rebuild)
        _eval_and_store("L2_docraw_s1024_bgebase", ch_s1024, d_l2, q_bgebase, gold, results_out, out_dir)

    # Shared BGE-M3 client & query vectors for L1b (256tok + BGE-M3) and L3 (1024/128 + BGE-M3)
    if "L1b" in args.only or "L3" in args.only:
        q_l3_path = work / "emb_queries_bgem3.npy"
        client = RemoteGPUClient(load_remote_gpu_url(args.url)) if args.mode == "live" else None
        if args.mode == "replay":
            if not q_l3_path.exists():
                raise RuntimeError(f"Missing BGE-M3 query embeddings {q_l3_path}. Run with --mode live when REMOTE_GPU_URL is online.")
            q_m3 = np.load(q_l3_path).astype(np.float32)
        else:
            if not args.force_rebuild and q_l3_path.exists():
                q_m3 = np.load(q_l3_path).astype(np.float32)
            else:
                q_m3 = client.embed(q_texts, max_length=512, batch_size=32)
                np.save(q_l3_path, q_m3)

        if "L1b" in args.only:
            emb_l1b_dir = work / "emb_L1b_bgem3"
            if args.mode == "replay":
                if not (emb_l1b_dir / "dense.npy").exists():
                    raise RuntimeError(f"Missing L1b BGE-M3 embeddings in {emb_l1b_dir}. Run with --mode live --only L1b.")
                d_l1b, ids_l1b = load_l2_dense(emb_l1b_dir)
                assert ids_l1b == [c["chunk_id"] for c in ch_l1]
            else:
                d_l1b = embed_bgem3_resumable(ch_l1, emb_l1b_dir, client, tag="L1b BGE-M3", max_length=512, batch_size=64, shard_size=2000, force=args.force_rebuild)
            _eval_and_store("L1b_docraw_tok256_bgem3", ch_l1, d_l1b, q_m3, gold, results_out, out_dir)

        if "L3" in args.only:
            emb_l3_dir = work / "emb_L3_bgem3"
            if args.mode == "replay":
                if not (emb_l3_dir / "dense.npy").exists():
                    raise RuntimeError(f"Missing L3 BGE-M3 embeddings in {emb_l3_dir}. Run with --mode live --only L3.")
                d_l3, ids_l3 = load_l2_dense(emb_l3_dir)
                assert ids_l3 == [c["chunk_id"] for c in ch_s1024]
            else:
                d_l3 = embed_bgem3_resumable(ch_s1024, emb_l3_dir, client, tag="L3 BGE-M3", max_length=1280, batch_size=32, shard_size=1000, force=args.force_rebuild)
            _eval_and_store("L3_docraw_s1024_bgem3", ch_s1024, d_l3, q_m3, gold, results_out, out_dir)

    metrics_path.write_text(json.dumps(results_out, indent=2, ensure_ascii=False), encoding="utf-8")
    inputs_m: Dict[str, Any] = {"gold": FB150_GOLD, "docling_raw_dir": str(DOCLING_RAW_84)}
    for fn in ("chunks_L1_docraw_tok256.jsonl", "chunks_L23_docraw_s1024.jsonl"):
        if (work / fn).exists():
            inputs_m[fn] = sha256_file(work / fn)
    write_manifest(
        out_dir / "run_manifest.json",
        version_id=cfg["version_id"],
        track="single_doc",
        mode=args.mode,
        config=cfg,
        inputs=inputs_m,
        outputs={"metrics": str(metrics_path)},
    )
    print(f"[SAVED] {metrics_path}", flush=True)


def _eval_and_store(vname: str, chunks: List[Dict[str, Any]], dense: np.ndarray, q_mat: np.ndarray, gold: List[Dict[str, Any]], results_out: Dict[str, Any], out_dir: Path) -> None:
    v_res: Dict[str, Any] = {
        "chunks": len(chunks),
        "multi_page_chunks": sum(1 for c in chunks if len(c["source_pages"]) > 1),
        "stores": {},
    }
    for st_name in ("single", "shared"):
        ords = dense_retrieve_orders(dense, chunks, q_mat, gold, store=st_name, top_n=200)
        summ, rows = eval_fb150_rankings(ords, chunks, gold, primary_k=6)
        v_res["stores"][st_name] = summ
        if st_name == "single":
            with open(out_dir / f"per_question_{vname}.jsonl", "w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            LOG.section(f"per question {vname}, store single (rank = first strict hit, compl6 = every evidence page in the first 6)")
            log_single_stages(LOG, {vname: rows})
    results_out["variants"][vname] = v_res
    for _st in ("single", "shared"):
        log_fb150_summary(LOG, {vname: v_res["stores"][_st]}, title=f"summary {vname}, store {_st} ({len(chunks):,} chunks)")
    s = v_res["stores"]["single"]
    pm, st, cx, dg = s["paper_metric"], s["strict_metric"], s["context_metric"], s["paper_vs_strict_diagnostics"]
    print(
        f"[{vname}] chunks={len(chunks):,} (multi_pg={v_res['multi_page_chunks']:,}) | "
        f"Paper: R@4={pm['std_R@4']:.2f} R@6={pm['std_R@6']:.2f} R@10={pm['std_R@10']:.2f} R@4k={pm['std_R@4096tok']:.2f} | "
        f"Strict: R@6={st['strict_R@6']:.2f} compl@6={st['compl@6']:.2f} MRR@10={st['MRR@10']:.4f} | "
        f"ctxU50={cx['ctx_union_50']:.2f} | clipped@6={dg['boundary_clipped_hits_k6']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
