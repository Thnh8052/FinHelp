"""Single-Doc v0: Paper Baselines (BL1 FinanceBench & BL2 ChunkingPaper) with Paper Metric + Strict Metric.

Runs 100% locally (PyMuPDF CPU + BAAI/bge-base-en-v1.5 on local CUDA GPU, 0 API, 0 remote GPU).
Supports --mode replay (reuses saved local vectors) and --mode live (rebuilds parse/chunks/vectors fresh).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
SINGLE_DIR = HERE.parent
VERSIONS_DIR = SINGLE_DIR.parent
sys.path.insert(0, str(VERSIONS_DIR))
sys.path.insert(0, str(SINGLE_DIR))

from _shared.datasets import FB150_GOLD, load_fb150, sha256_file
from _shared.manifest import write_manifest
from _shared.runlog import RunLog, log_fb150_summary, log_single_stages
from _shared.metrics import eval_fb150_rankings
from _single_common import (
    build_fixed_tok_chunks,
    build_lc1024_chunks,
    dense_retrieve_orders,
    embed_bge_base_cached,
    parse_pymupdf_eval84,
)


LOG = None


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("replay", "live"), default="replay")
    ap.add_argument("--force-rebuild", action="store_true")
    args = ap.parse_args()
    global LOG
    with RunLog(HERE / "results" / "run.log", "single_v0_paper_baselines", args.mode) as LOG:
        LOG.config(json.loads((HERE / "config.json").read_text(encoding="utf-8")))
        LOG.inputs({"gold": FB150_GOLD, "parsed PDFs": HERE / "work" / "parsed_pymupdf"})
        _run(args)


def _run(args) -> None:
    force =args.force_rebuild or (args.mode == "live")
    gold = load_fb150()
    work = HERE / "work"
    parsed_dir = parse_pymupdf_eval84(work / "parsed_pymupdf", force=force)

    q_texts = [g["question"] for g in gold]
    q_ids = [g["financebench_id"] for g in gold]
    q_mat = embed_bge_base_cached(q_texts, q_ids, work / "emb_queries_bgebase", force=force)

    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    results_out: Dict[str, Any] = {"version_id": cfg["version_id"], "variants": {}}
    out_dir = HERE / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    builders = [
        ("BL1_fb_lc1024", lambda: build_lc1024_chunks(parsed_dir, prefix="pm_lc1024")),
        ("BL2_cp_tok256", lambda: build_fixed_tok_chunks(parsed_dir, size=256, prefix="pm_tok256")),
    ]

    for vname, build_fn in builders:
        cpath = work / f"chunks_{vname}.jsonl"
        if cpath.exists() and not force:
            chunks = [json.loads(l) for l in open(cpath, encoding="utf-8") if l.strip()]
        else:
            chunks = build_fn()
            cpath.parent.mkdir(parents=True, exist_ok=True)
            with open(cpath, "w", encoding="utf-8") as f:
                for c in chunks:
                    f.write(json.dumps(c, ensure_ascii=False) + "\n")

        dense = embed_bge_base_cached([c["text"] for c in chunks], [c["chunk_id"] for c in chunks], work / f"emb_{vname}", force=force)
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

    (out_dir / "metrics.json").write_text(json.dumps(results_out, indent=2, ensure_ascii=False), encoding="utf-8")
    write_manifest(
        out_dir / "run_manifest.json",
        version_id=cfg["version_id"],
        track="single_doc",
        mode=args.mode,
        config=cfg,
        inputs={"gold": FB150_GOLD, "chunks_BL1_sha256": sha256_file(work / "chunks_BL1_fb_lc1024.jsonl"), "chunks_BL2_sha256": sha256_file(work / "chunks_BL2_cp_tok256.jsonl")},
        outputs={"metrics": str(out_dir / "metrics.json")},
    )
    print(f"[SAVED] {out_dir / 'metrics.json'}", flush=True)


if __name__ == "__main__":
    main()
