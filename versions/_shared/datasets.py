"""Canonical dataset loaders and SHA-256 integrity helpers for versions/."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

SHARED_DIR = Path(__file__).resolve().parent
VERSIONS_DIR = SHARED_DIR.parent
PROD_ROOT = VERSIONS_DIR.parent
BACKEND_DIR = PROD_ROOT / "backend"
# Inputs live in versions/_data/ (same layout as the former experiments/ root; NTFS hardlinks of the files versions/ reads, built 2026-12-02
# by versions/_restructure/build_data.py). Was: PROD_ROOT / "experiments". The name EXP_DIR is kept so no other file changes.
EXP_DIR = VERSIONS_DIR / "_data"
SNAPSHOTS_DIR = SHARED_DIR / "snapshots"

# Canonical PDFs (only the 2 main evaluation corpora: 84 + 50 = 134 PDFs)
EVAL_84_PDFS = EXP_DIR / "data" / "pdfs" / "eval_84"
HELDOUT_50_PDFS = EXP_DIR / "data" / "pdfs" / "heldout_50"

# Canonical Gold datasets (the only 2 question sets)
FB150_GOLD = EXP_DIR / "data" / "gold_v1" / "financebench_150" / "financebench_open_source.jsonl"
V2_GOLD = EXP_DIR / "data" / "gold_review" / "multidoc_gold_200_v2_company_split.jsonl"
V2_SPLIT_MANIFEST = EXP_DIR / "data" / "gold_review" / "split_manifest.json"
V2_CATALOG = EXP_DIR / "outputs" / "cache" / "multi_doc_planner" / "catalog_vlm3.jsonl"

# Canonical parsing & chunk/embedding sources
DOCLING_RAW_84 = EXP_DIR / "outputs" / "parsing" / "1_docling_raw" / "eval_84"
DOCLING_PP_84 = EXP_DIR / "outputs" / "parsing_report" / "audit_b5_2026-11-25" / "pp" / "eval_84"
DOCLING_PP_50 = EXP_DIR / "outputs" / "parsing_report" / "audit_b5_2026-11-25" / "pp" / "heldout_50"
CHUNKS_AUDIT_DIR = EXP_DIR / "outputs" / "chunking_audit"
EMB_AUDIT_DIR = EXP_DIR / "outputs" / "embedding" / "audit_2026-11-25"

_COMP_NONALNUM_RE = re.compile(r"[^a-z0-9]")
_FILING_YEAR_SPLIT_RE = re.compile(r"_(?:19|20)\d{2}(?:[Qq][1-4])?(?=_|$)")


def nd(value: Any) -> str:
    return str(value or "").lower().replace("-", "_").strip()


def norm_company(value: Any) -> str:
    return _COMP_NONALNUM_RE.sub("", str(value or "").lower())


def doc_company(doc_id: str) -> str:
    head = _FILING_YEAR_SPLIT_RE.split(str(doc_id or ""), maxsplit=1)[0]
    return norm_company(head)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_file_list(paths: Sequence[Path], base: Path | None = None) -> str:
    h = hashlib.sha256()
    for p in sorted(paths, key=lambda x: str(x).lower()):
        rel = str(p.relative_to(base)).replace("\\", "/") if base else p.name
        h.update(f"{rel}:{p.stat().st_size}:{sha256_file(p)}\n".encode("utf-8"))
    return h.hexdigest()


def list_pdfs(pdf_dir: Path) -> List[Path]:
    return sorted(p for p in pdf_dir.glob("*.pdf") if p.is_file())


def load_fb150() -> List[Dict[str, Any]]:
    rows = [json.loads(line) for line in open(FB150_GOLD, encoding="utf-8") if line.strip()]
    assert len(rows) == 150, f"Expected 150 FB150 questions, got {len(rows)}"
    docs = {nd(r["doc_name"]) for r in rows}
    assert len(docs) == 84, f"Expected 84 unique filings in FB150, got {len(docs)}"
    return rows


def load_gold_v2() -> List[Dict[str, Any]]:
    rows = [json.loads(line) for line in open(V2_GOLD, encoding="utf-8") if line.strip()]
    assert len(rows) == 200, f"Expected 200 Gold v2 questions, got {len(rows)}"
    splits = Counter(r.get("provenance", {}).get("split") for r in rows)
    assert dict(splits) == {"dev": 140, "test": 60}, f"Unexpected Gold v2 split: {dict(splits)}"
    scored = sum(1 for r in rows if any("evidence_page_num" in e for e in (r.get("evidence") or [])))
    assert scored == 187, f"Expected 187 scored Gold v2 questions, got {scored}"
    return rows


def load_catalog_v2() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    with open(V2_CATALOG, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            out[nd(r["doc"])] = r
    assert len(out) == 50, f"Expected 50 catalog entries, got {len(out)}"
    return out


def to_eval_chunk(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a chunk record (from chunking_audit or custom jsonl) to unified schema."""
    text = raw["text"]
    ctype = raw.get("chunk_type") or ("table" if "|---" in text else "text")
    ptok_raw = raw.get("tokens_per_page") or raw.get("page_tok") or {}
    ptok = {str(k): int(v) for k, v in ptok_raw.items()}
    pages_raw = raw.get("pages") or raw.get("source_pages")
    pages = [int(p) for p in (pages_raw if pages_raw is not None else sorted(int(k) for k in ptok))]
    tok = int(raw.get("tokens") if "tokens" in raw else raw.get("token_count", 0))
    doc_id = raw.get("doc") or raw.get("doc_id") or ""
    return {
        "doc_id": doc_id,
        "chunk_id": raw["chunk_id"],
        "text": text,
        "token_count": tok,
        "page_tok": ptok,
        "source_pages": pages,
        "page_num": pages[0] if pages else int(raw.get("page_num", 1)),
        "chunk_type": ctype,
        "has_tbl": ctype == "table",
        "section": raw.get("section"),
    }


def load_chunks_jsonl(path: Path) -> List[Dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return [to_eval_chunk(json.loads(line)) for line in f if line.strip()]


def load_audit_chunks(method: str, ds: str) -> List[Dict[str, Any]]:
    return load_chunks_jsonl(CHUNKS_AUDIT_DIR / method / f"chunks_{ds}.jsonl")


def load_l2_dense(emb_dir: Path) -> Tuple[np.ndarray, List[str]]:
    ids = json.loads((emb_dir / "chunk_ids.json").read_text(encoding="utf-8"))
    mat = np.load(emb_dir / "dense.npy").astype(np.float32)
    norms = np.maximum(np.linalg.norm(mat, axis=1, keepdims=True), 1e-12)
    return (mat / norms).astype(np.float32), ids
