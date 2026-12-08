"""Build versions/_data/ from NTFS hardlinks of the files versions/ reads from experiments/ (2026-12-02).

Same relative layout as experiments/, so only the root changes (datasets.EXP_DIR). No bytes are copied
(os.link), so extra disk use is ~0. Re-runnable: existing destination files that are already the same inode are skipped.
Writes versions/_data/MANIFEST.csv (relative path, size, source path, link count at build time).
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

PROD = Path(__file__).resolve().parents[2]
SRC_ROOT = PROD / "experiments"
DST_ROOT = PROD / "versions" / "_data"

# Everything below is read by versions/ (datasets.py constants + seed caches + plans + the G3 ablation); a directory means "all files in it".
ITEMS = [
    "data/pdfs/eval_84",
    "data/pdfs/heldout_50",
    "data/gold_v1/financebench_150/financebench_open_source.jsonl",
    "data/gold_review/multidoc_gold_200_v2_company_split.jsonl",
    "data/gold_review/split_manifest.json",
    "outputs/cache/multi_doc_planner/catalog_vlm3.jsonl",
    "outputs/cache/multi_doc_planner/catalog_heldout50.jsonl",
    "outputs/parsing/1_docling_raw/eval_84",
    "outputs/parsing_report/audit_b5_2026-11-25/pp/eval_84",
    "outputs/parsing_report/audit_b5_2026-11-25/pp/heldout_50",
    "outputs/chunking_audit/st1024",
    "outputs/chunking_audit/st1024_chandra",
    "outputs/embedding/audit_2026-11-25/st1024",
    "outputs/embedding/audit_2026-11-25/st1024_chandra",
    "outputs/retrieval_audit/cache/fb150_qwen_scores.jsonl",
    "outputs/retrieval_audit/cache/gold_v2_query_vectors.pkl",
    "outputs/retrieval_audit/cache/gold_v2_qwen_scores.jsonl",
    "outputs/gold_v2/plans_v2gold.json",
    *[f"outputs/gold_v2/plans_wrong_{n}.json" for n in ("k3_u0", "k3_u1", "k3_u2", "k3_u3", "k4", "k5")],
    # eval_routing_suite.py is NOT hardlinked: it hard-codes ROOT/EXP, so a real (edited) copy lives in versions/_data/scripts/ (see EDITS.md)
]


def lp(p: Path) -> str:
    return "\\\\?\\" + str(p) if os.name == "nt" else str(p)


def files_of(rel: str):
    p = SRC_ROOT / rel
    if p.is_file():
        yield p
    else:
        for root, _dirs, names in os.walk(p):
            for n in names:
                yield Path(root) / n


def main() -> None:
    rows, linked, skipped = [], 0, 0
    for rel in ITEMS:
        if not (SRC_ROOT / rel).exists():
            raise SystemExit(f"MISSING source: {rel}")
        for src in files_of(rel):
            dst = DST_ROOT / src.relative_to(SRC_ROOT)
            os.makedirs(lp(dst.parent), exist_ok=True)
            if os.path.exists(lp(dst)):
                if os.path.samefile(lp(src), lp(dst)):
                    skipped += 1
                else:
                    raise SystemExit(f"destination exists and is a different file: {dst}")
            else:
                os.link(lp(src), lp(dst))
                linked += 1
            st = os.stat(lp(dst))
            rows.append((dst.relative_to(DST_ROOT).as_posix(), st.st_size, str(src), st.st_nlink))
    with open(DST_ROOT / "MANIFEST.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["relative_path", "size_bytes", "source_path", "nlink_at_build"])
        w.writerows(rows)
    print(f"hardlinked {linked}, already linked {skipped}, total {len(rows)} files, {sum(r[1] for r in rows) / 1e6:.1f} MB (no bytes copied)")


if __name__ == "__main__":
    main()
