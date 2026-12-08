"""Single-Doc v2: Docling fixed (25/11) + st1024 + BGE-M3 + Qwen3-Reranker + fresh sub-queries (R0..R3f)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SINGLE_DIR = HERE.parent
VERSIONS_DIR = SINGLE_DIR.parent
sys.path.insert(0, str(VERSIONS_DIR))
sys.path.insert(0, str(SINGLE_DIR))

from _shared.datasets import EXP_DIR
from _single_common import run_st1024_single_version


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("replay", "live"), default="replay")
    ap.add_argument("--url", default="")
    ap.add_argument("--save-snapshot", action="store_true")
    ap.add_argument("--timing-sample", type=int, default=0)
    ap.add_argument("--no-seed-cache", action="store_true", help="In live mode, ignore old experiments Qwen cache and score fresh")
    ap.add_argument("--rebuild-embeddings", action="store_true", help="Rebuild BGE-M3 chunk embeddings from 0 into work/")
    args = ap.parse_args()

    seeds = () if args.no_seed_cache else (EXP_DIR / "outputs" / "retrieval_audit" / "cache" / "fb150_qwen_scores.jsonl",)
    run_st1024_single_version(
        version_dir=HERE,
        version_id="single_v2_st1024_rerank_subq",
        chunk_method="st1024",
        mode=args.mode,
        remote_url=args.url,
        save_snapshot=args.save_snapshot,
        timing_sample=args.timing_sample,
        seed_qwen_paths=seeds,
        rebuild_embeddings=args.rebuild_embeddings,
    )


if __name__ == "__main__":
    main()
