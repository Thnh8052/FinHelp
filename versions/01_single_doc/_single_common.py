"""Shared Single-Doc (FinanceBench 150 / eval_84) parsing, chunking, embedding, retrieval, and reranking helpers."""
from __future__ import annotations

import json
import math
import pickle
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import fitz
import numpy as np
import tiktoken

SINGLE_DIR = Path(__file__).resolve().parent
VERSIONS_DIR = SINGLE_DIR.parent
if str(VERSIONS_DIR) not in sys.path:
    sys.path.insert(0, str(VERSIONS_DIR))

from _shared.datasets import (
    BACKEND_DIR,
    EMB_AUDIT_DIR,
    EVAL_84_PDFS,
    FB150_GOLD,
    SNAPSHOTS_DIR,
    list_pdfs,
    load_audit_chunks,
    load_fb150,
    load_l2_dense,
    nd,
    sha256_file,
)
from _shared.gpu_client import QwenScoreStore, RemoteGPUClient, load_or_rebuild_audit_dense, load_remote_gpu_url
from _shared.manifest import write_manifest
from _shared.runlog import RunLog, log_fb150_summary, log_single_stages
from _shared.metrics import eval_fb150_rankings

_BGE_TOK = None
_CL100K = None


class _FastTokenizerAdapter:
    """Thin adapter around `tokenizers.Tokenizer` matching `.encode(..., add_special_tokens=False)` and `.decode(...)`."""

    def __init__(self, tok):
        self._tok = tok

    def encode(self, text: str, add_special_tokens: bool = False) -> List[int]:
        return self._tok.encode(text, add_special_tokens=add_special_tokens).ids

    def decode(self, ids: Sequence[int], skip_special_tokens: bool = True) -> str:
        return self._tok.decode(list(ids), skip_special_tokens=skip_special_tokens)


def get_bge_m3_tokenizer():
    global _BGE_TOK
    if _BGE_TOK is None:
        local_json = BACKEND_DIR / "storage" / "models" / "bge-m3-fp16" / "tokenizer.json"
        if local_json.exists():
            from tokenizers import Tokenizer
            _BGE_TOK = _FastTokenizerAdapter(Tokenizer.from_file(str(local_json)))
        else:
            from transformers import AutoTokenizer
            try:
                _BGE_TOK = AutoTokenizer.from_pretrained("BAAI/bge-m3", use_fast=True, local_files_only=True)
            except OSError:
                _BGE_TOK = AutoTokenizer.from_pretrained("BAAI/bge-m3", use_fast=True)
    return _BGE_TOK


def get_cl100k():
    global _CL100K
    if _CL100K is None:
        _CL100K = tiktoken.get_encoding("cl100k_base")
    return _CL100K


def bge_tok_count(text: str) -> int:
    return len(get_bge_m3_tokenizer().encode(text, add_special_tokens=False)) if text else 0


# --------------------------------------------------------------------------- Pure-stdlib RecursiveCharacterTextSplitter

def recursive_char_split(
    text: str,
    *,
    chunk_size: int = 1024,
    chunk_overlap: int = 30,
    separators: Sequence[str] = ("\n\n", "\n", " ", ""),
) -> List[str]:
    """Exact recursive character splitting matching LangChain's RecursiveCharacterTextSplitter."""
    if not text or not text.strip():
        return []
    if len(text) <= chunk_size:
        return [text]

    sep = separators[-1]
    next_seps: Sequence[str] = ()
    for i, s in enumerate(separators):
        if s == "" or s in text:
            sep = s
            next_seps = separators[i + 1 :]
            break

    splits = list(text) if sep == "" else text.split(sep)
    good: List[str] = []
    chunks: List[str] = []

    def _merge(parts: List[str], joiner: str) -> List[str]:
        out: List[str] = []
        cur: List[str] = []
        cur_len = 0
        sep_len = len(joiner)
        for p in parts:
            plen = len(p)
            add_len = plen + (sep_len if cur else 0)
            if cur and cur_len + add_len > chunk_size:
                doc = joiner.join(cur).strip()
                if doc:
                    out.append(doc)
                while cur and (cur_len > chunk_overlap or (cur_len + plen + (sep_len if cur else 0) > chunk_size and cur_len > 0)):
                    removed = cur.pop(0)
                    cur_len -= len(removed) + (sep_len if cur else 0)
            cur.append(p)
            cur_len += plen + (sep_len if len(cur) > 1 else 0)
        if cur:
            doc = joiner.join(cur).strip()
            if doc:
                out.append(doc)
        return out

    for piece in splits:
        if len(piece) <= chunk_size:
            good.append(piece)
        else:
            if good:
                chunks.extend(_merge(good, sep))
                good = []
            if not next_seps:
                chunks.append(piece)
            else:
                chunks.extend(recursive_char_split(piece, chunk_size=chunk_size, chunk_overlap=chunk_overlap, separators=next_seps))
    if good:
        chunks.extend(_merge(good, sep))
    return chunks


# --------------------------------------------------------------------------- PyMuPDF parser & chunk builders (v0 & v1)

def parse_pymupdf_eval84(out_dir: Path, *, force: bool = False) -> Path:
    """Deterministic PyMuPDF page-by-page extraction of all 84 eval_84 PDFs."""
    pdfs = list_pdfs(EVAL_84_PDFS)
    assert len(pdfs) == 84
    marker = out_dir / "_done_84.json"
    if marker.exists() and not force:
        return out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    n_pages = 0
    for pdf in pdfs:
        pdir = out_dir / pdf.stem / "pages"
        pdir.mkdir(parents=True, exist_ok=True)
        with fitz.open(pdf) as doc:
            for i, page in enumerate(doc, 1):
                (pdir / f"page_{i:03d}.md").write_text(page.get_text(), encoding="utf-8")
                n_pages += 1
    marker.write_text(json.dumps({"docs": len(pdfs), "pages": n_pages}, indent=2), encoding="utf-8")
    return out_dir


def _doc_pages(src_dir: Path) -> List[Tuple[str, List[Tuple[int, str]]]]:
    docs = sorted(d.name for d in src_dir.iterdir() if d.is_dir() and (d / "pages").is_dir())
    assert len(docs) == 84, f"Expected 84 parsed doc dirs in {src_dir}, got {len(docs)}"
    out = []
    for d in docs:
        pages = []
        for pf in sorted((src_dir / d / "pages").glob("page_*.md")):
            pn = int(pf.stem.split("_")[1])
            pages.append((pn, pf.read_text(encoding="utf-8")))
        out.append((d, pages))
    return out


def build_lc1024_chunks(src_dir: Path, prefix: str = "pm_lc1024") -> List[Dict[str, Any]]:
    """BL1: FinanceBench paper baseline — RecursiveCharacterTextSplitter(1024 chars, overlap 30) per page."""
    tok = get_bge_m3_tokenizer()
    chunks: List[Dict[str, Any]] = []
    for doc_id, pages in _doc_pages(src_dir):
        idx = 0
        for pn, md in pages:
            for piece in recursive_char_split(md, chunk_size=1024, chunk_overlap=30):
                t = piece.strip()
                if not t:
                    continue
                idx += 1
                nt = len(tok.encode(t, add_special_tokens=False))
                chunks.append({
                    "doc_id": doc_id,
                    "chunk_id": f"{doc_id}_{prefix}_{idx:04d}",
                    "text": t,
                    "token_count": nt,
                    "page_tok": {str(pn): max(1, nt)},
                    "source_pages": [pn],
                    "page_num": pn,
                    "chunk_type": "text",
                    "has_tbl": False,
                })
    return chunks


def build_fixed_tok_chunks(src_dir: Path, *, size: int = 256, prefix: str = "pm_tok256") -> List[Dict[str, Any]]:
    """BL2 & L1: ChunkingPaper 'Base n' — whole-doc fixed n-token windows (cl100k_base, 0 overlap)."""
    enc = get_cl100k()
    bge = get_bge_m3_tokenizer()
    chunks: List[Dict[str, Any]] = []
    for doc_id, pages in _doc_pages(src_dir):
        all_ids: List[int] = []
        all_pgs: List[int] = []
        for pn, md in pages:
            if not md.strip():
                continue
            ids = enc.encode(md, disallowed_special=())
            all_ids.extend(ids)
            all_pgs.extend([pn] * len(ids))
        idx = 0
        for s in range(0, len(all_ids), size):
            w_ids = all_ids[s : s + size]
            w_pgs = all_pgs[s : s + size]
            txt = enc.decode(w_ids).strip()
            if not txt:
                continue
            idx += 1
            pt: Dict[str, int] = {}
            for p in w_pgs:
                pt[str(p)] = pt.get(str(p), 0) + 1
            nt = len(bge.encode(txt, add_special_tokens=False))
            chunks.append({
                "doc_id": doc_id,
                "chunk_id": f"{doc_id}_{prefix}_{idx:04d}",
                "text": txt,
                "token_count": nt,
                "page_tok": pt,
                "source_pages": sorted(set(w_pgs)),
                "page_num": w_pgs[0],
                "chunk_type": "text",
                "has_tbl": False,
            })
    return chunks


def build_sliding_bge_chunks(src_dir: Optional[Path], *, size: int = 1024, overlap: int = 128, prefix: str = "dr_s1024",
                             doc_pages: Optional[List[Tuple[str, List[Tuple[int, str]]]]] = None) -> List[Dict[str, Any]]:
    """L2 & L3: Whole-document sliding window 1024/128 in BGE-M3 tokens with exact per-page token counts.
    `doc_pages` (added 04/12/2026 for 04_end_to_end/stores_2x2.py): [(report, [(page, text)])] instead of reading `src_dir`."""
    bge = get_bge_m3_tokenizer()
    step = size - overlap
    chunks: List[Dict[str, Any]] = []
    for doc_id, pages in (doc_pages if doc_pages is not None else _doc_pages(src_dir)):
        all_ids: List[int] = []
        all_pgs: List[int] = []
        for pn, md in pages:
            if not md.strip():
                continue
            ids = bge.encode(md, add_special_tokens=False)
            all_ids.extend(ids)
            all_pgs.extend([pn] * len(ids))
        idx = 0
        pos = 0
        n_tot = len(all_ids)
        while pos < n_tot:
            end = min(pos + size, n_tot)
            w_ids = all_ids[pos:end]
            w_pgs = all_pgs[pos:end]
            txt = bge.decode(w_ids, skip_special_tokens=True).strip()
            if txt:
                idx += 1
                pt: Dict[str, int] = {}
                for p in w_pgs:
                    pt[str(p)] = pt.get(str(p), 0) + 1
                chunks.append({
                    "doc_id": doc_id,
                    "chunk_id": f"{doc_id}_{prefix}_{idx:04d}",
                    "text": txt,
                    "token_count": len(w_ids),
                    "page_tok": pt,
                    "source_pages": sorted(set(w_pgs)),
                    "page_num": w_pgs[0],
                    "chunk_type": "table" if "|---" in txt else "text",
                    "has_tbl": "|---" in txt,
                })
            if end >= n_tot:
                break
            pos += step
    return chunks


# --------------------------------------------------------------------------- Local bge-base-en-v1.5 embedding (GPU)

def embed_bge_base_cached(
    texts: Sequence[str],
    ids: Sequence[str],
    out_dir: Path,
    *,
    model_name: str = "BAAI/bge-base-en-v1.5",
    batch_size: int = 64,
    force: bool = False,
) -> np.ndarray:
    """Embed texts locally on CUDA (or CPU fallback) with SentenceTransformer; L2 normalized float32."""
    emb_path = out_dir / "dense.npy"
    ids_path = out_dir / "chunk_ids.json"
    if not force and emb_path.exists() and ids_path.exists():
        if json.loads(ids_path.read_text(encoding="utf-8")) == list(ids):
            mat = np.load(emb_path).astype(np.float32)
            norms = np.maximum(np.linalg.norm(mat, axis=1, keepdims=True), 1e-12)
            return (mat / norms).astype(np.float32)

    import torch
    from sentence_transformers import SentenceTransformer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"  [bge-base] Loading {model_name} on {device} for {len(texts):,} texts...", flush=True)
    t0 = time.perf_counter()
    mkw = {"dtype": torch.float16} if device == "cuda" else {}
    model = SentenceTransformer(model_name, device=device, model_kwargs=mkw)
    vecs = model.encode(
        list(texts),
        batch_size=batch_size,
        show_progress_bar=False,
        normalize_embeddings=True,
        convert_to_numpy=True,
    ).astype(np.float16)
    out_dir.mkdir(parents=True, exist_ok=True)
    np.save(emb_path, vecs)
    ids_path.write_text(json.dumps(list(ids), ensure_ascii=False), encoding="utf-8")
    dur = round(time.perf_counter() - t0, 2)
    (out_dir / "embed_meta.json").write_text(json.dumps({"model": model_name, "device": device, "n": len(texts), "sec": dur}, indent=2), encoding="utf-8")
    print(f"  [bge-base] Embedded {len(texts):,} texts in {dur}s -> {out_dir}", flush=True)
    del model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    mat = vecs.astype(np.float32)
    norms = np.maximum(np.linalg.norm(mat, axis=1, keepdims=True), 1e-12)
    return (mat / norms).astype(np.float32)


# --------------------------------------------------------------------------- Dense retrieval, RRF, and Qwen3 reranking

def dense_retrieve_orders(
    dense_mat: np.ndarray,
    chunks: Sequence[Dict[str, Any]],
    q_mat: np.ndarray,
    gold: Sequence[Dict[str, Any]],
    *,
    store: str = "single",
    top_n: int = 200,
) -> List[np.ndarray]:
    doc_arr = [nd(c["doc_id"]) for c in chunks]
    by_doc: Dict[str, np.ndarray] = {}
    for i, d in enumerate(doc_arr):
        by_doc.setdefault(d, []).append(i)
    by_doc = {d: np.asarray(v, dtype=np.int32) for d, v in by_doc.items()}

    orders: List[np.ndarray] = []
    for qi, gq in enumerate(gold):
        qv = q_mat[qi]
        if store == "single":
            idx = by_doc[nd(gq["doc_name"])]
            sc = dense_mat[idx] @ qv
            ord_idx = idx[np.argsort(-sc, kind="stable")[:top_n]]
        else:
            sc = dense_mat @ qv
            k = min(top_n, len(sc))
            part = np.argpartition(-sc, k - 1)[:k]
            ord_idx = part[np.argsort(-sc[part], kind="stable")]
        orders.append(ord_idx.astype(np.int32))
    return orders


def rrf_orders_weighted(
    dense_mat: np.ndarray,
    chunks: Sequence[Dict[str, Any]],
    q_mat: np.ndarray,
    sub_map: Dict[str, Dict[str, Any]],
    gold: Sequence[Dict[str, Any]],
    *,
    store: str = "single",
    top_n: int = 200,
    rrf_k: int = 60,
    q_weight: float = 2.0,
) -> List[np.ndarray]:
    """Single-doc production R2: RRF(question x 2.0 + first 3 sub-queries x 1.0) over BGE-M3 dense."""
    doc_arr = [nd(c["doc_id"]) for c in chunks]
    by_doc: Dict[str, np.ndarray] = {}
    for i, d in enumerate(doc_arr):
        by_doc.setdefault(d, []).append(i)
    by_doc = {d: np.asarray(v, dtype=np.int32) for d, v in by_doc.items()}

    orders: List[np.ndarray] = []
    for qi, gq in enumerate(gold):
        qid = gq["financebench_id"]
        sub_vecs = sub_map.get(qid, {}).get("dense")
        vecs = [q_mat[qi]] + ([sub_vecs[j] for j in range(len(sub_vecs))] if sub_vecs is not None and len(sub_vecs) else [])
        weights = [q_weight] + [1.0] * (len(vecs) - 1)

        if store == "single":
            idx = by_doc[nd(gq["doc_name"])]
            sub_mat = dense_mat[idx]
            cand_scores: Dict[int, float] = {}
            k = min(top_n, len(idx))
            for v, w in zip(vecs, weights):
                sc = sub_mat @ v
                top_local = np.argsort(-sc, kind="stable")[:k]
                for rank, li in enumerate(top_local):
                    ci = int(idx[int(li)])
                    cand_scores[ci] = cand_scores.get(ci, 0.0) + w / (rrf_k + rank)
            # ties keep first-seen order (question first, then sub-queries), as production fusion.rrf_merge does; before 04/12/2026 they went
            # by chunk index, which differed from production on 1 of 150 questions (test_single_doc_ladder_equals_production_retrieve_research)
            ranked = sorted(cand_scores.items(), key=lambda x: -x[1])[:top_n]
            ord_idx = np.asarray([ci for ci, _ in ranked], dtype=np.int32)
        else:
            cand_scores: Dict[int, float] = {}
            for v, w in zip(vecs, weights):
                sc = dense_mat @ v
                k = min(top_n, len(sc))
                part = np.argpartition(-sc, k - 1)[:k]
                top_i = part[np.argsort(-sc[part], kind="stable")]
                for rank, ci in enumerate(top_i):
                    cand_scores[int(ci)] = cand_scores.get(int(ci), 0.0) + w / (rrf_k + rank)
            # ties keep first-seen order (question first, then sub-queries), as production fusion.rrf_merge does; before 04/12/2026 they went
            # by chunk index, which differed from production on 1 of 150 questions (test_single_doc_ladder_equals_production_retrieve_research)
            ranked = sorted(cand_scores.items(), key=lambda x: -x[1])[:top_n]
            ord_idx = np.asarray([ci for ci, _ in ranked], dtype=np.int32)
        orders.append(ord_idx)
    return orders


def load_qwen_token_counter() -> Callable[[str], int]:
    tok_json = BACKEND_DIR / "storage" / "models" / "qwen3-reranker-0.6b" / "tokenizer.json"
    if tok_json.exists():
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(str(tok_json))
        cache: Dict[str, int] = {}

        def count(s: str) -> int:
            v = cache.get(s)
            if v is None:
                v = len(tok.encode(s, add_special_tokens=False).ids)
                if len(cache) < 200_000:
                    cache[s] = v
            return v
        return count
    return lambda s: int(math.ceil(len(s.split()) * 1.35))


def rerank_fb150_stage(
    first_orders: Sequence[np.ndarray],
    chunks: Sequence[Dict[str, Any]],
    gold: Sequence[Dict[str, Any]],
    qwen_store: QwenScoreStore,
    *,
    pool: int = 20,
    rrf_k: int = 60,
) -> Tuple[List[np.ndarray], List[np.ndarray], Dict[str, Any], List[Tuple[str, str]]]:
    """Rerank top-`pool` of `first_orders` with Qwen3-Reranker -> returns (pure_orders, fused_orders, cost_stats, pairs)."""
    qwen_tok = load_qwen_token_counter()
    all_pairs: List[Tuple[str, str]] = []
    for qi, gq in enumerate(gold):
        q_txt = gq["question"]
        for idx in first_orders[qi][:pool]:
            all_pairs.append((q_txt, chunks[int(idx)]["text"]))

    new_cnt, score_s = qwen_store.ensure_pairs(all_pairs)
    pure_orders: List[np.ndarray] = []
    fused_orders: List[np.ndarray] = []
    pair_counts: List[int] = []
    tok_totals: List[int] = []

    for qi, gq in enumerate(gold):
        q_txt = gq["question"]
        o = first_orders[qi]
        p = [int(i) for i in o[:pool]]
        sc_arr = np.asarray([qwen_store.get(q_txt, chunks[idx]["text"]) for idx in p], dtype=np.float64)
        rk_qwen = np.empty(len(p), dtype=np.float64)
        rk_qwen[np.argsort(-sc_arr, kind="stable")] = np.arange(len(p))
        fuse = 1.0 / (rrf_k + np.arange(len(p))) + 1.0 / (rrf_k + rk_qwen)
        p_arr = np.asarray(p, dtype=np.int32)
        pure_orders.append(np.concatenate([p_arr[np.argsort(-sc_arr, kind="stable")], o[len(p):]]))
        fused_orders.append(np.concatenate([p_arr[np.argsort(-fuse, kind="stable")], o[len(p):]]))
        pair_counts.append(len(p))
        tok_totals.append(sum(min(8192, qwen_tok(q_txt) + qwen_tok(chunks[idx]["text"]) + 40) for idx in p))

    stats = {
        "pool": pool,
        "rerank_pairs_per_q": round(float(np.mean(pair_counts)), 2),
        "rerank_tokens_per_q": round(float(np.mean(tok_totals)), 1),
        "newly_scored_pairs": new_cnt,
        "live_score_sec": score_s,
    }
    return pure_orders, fused_orders, stats, all_pairs


def ensure_fb150_query_vectors(
    gold: Sequence[Dict[str, Any]],
    subq_snapshot: Path,
    qvec_path: Path,
    *,
    mode: str = "replay",
    client: Optional[RemoteGPUClient] = None,
    force_live: bool = False,
) -> Dict[str, Any]:
    """Load or embed BGE-M3 vectors for 150 FB150 questions + their fresh sub-queries."""
    subq_data = json.loads(subq_snapshot.read_text(encoding="utf-8"))
    items = subq_data["items"]
    expected_sha = sha256_file(subq_snapshot)

    if not force_live and qvec_path.exists():
        payload = pickle.loads(qvec_path.read_bytes())
        if payload.get("subq_sha256") == expected_sha:
            return payload
        if mode == "replay":
            raise RuntimeError(f"Query vector snapshot {qvec_path} does not match {subq_snapshot} SHA-256")

    if mode == "replay":
        raise RuntimeError(f"Missing query vector snapshot {qvec_path}. Run with --mode live --save-snapshot first.")
    if client is None:
        raise RuntimeError("RemoteGPUClient required to embed FB150 queries")

    q_texts = [g["question"] for g in gold]
    q_mat = client.embed(q_texts, max_length=512, batch_size=32)

    all_subs: List[str] = []
    slices: Dict[str, Tuple[int, int, List[str]]] = {}
    for g in gold:
        qid = g["financebench_id"]
        subs = list(items[qid]["queries"])[:3]
        a = len(all_subs)
        all_subs.extend(subs)
        slices[qid] = (a, len(all_subs), subs)

    s_mat = client.embed(all_subs, max_length=512, batch_size=32) if all_subs else np.zeros((0, 1024), dtype=np.float32)
    sub_map = {qid: {"texts": subs, "dense": s_mat[a:b]} for qid, (a, b, subs) in slices.items()}
    payload = {
        "subq_sha256": expected_sha,
        "qids": [g["financebench_id"] for g in gold],
        "dense": q_mat,
        "sub": sub_map,
    }
    qvec_path.parent.mkdir(parents=True, exist_ok=True)
    qvec_path.write_bytes(pickle.dumps(payload, protocol=pickle.HIGHEST_PROTOCOL))
    return payload


def run_st1024_single_version(**kw: Any) -> Dict[str, Any]:
    """Runs `_run_st1024` with a detailed run log: <version_dir>/results/run.log (run_live.log for a live run that does not save the snapshot)."""
    name = "run_live.log" if kw.get("mode") == "live" and not kw.get("save_snapshot") else "run.log"
    with RunLog(kw["version_dir"] / "results" / name, kw["version_id"], kw["mode"]) as log:
        return _run_st1024(log=log, **kw)


def _run_st1024(
    *,
    log: Any,
    version_dir: Path,
    version_id: str,
    chunk_method: str,
    mode: str,
    remote_url: str = "",
    save_snapshot: bool = False,
    timing_sample: int = 0,
    seed_qwen_paths: Sequence[Path] = (),
    rebuild_embeddings: bool = False,
) -> Dict[str, Any]:
    """Unified runner for v2_st1024_rerank_subq and v3_chandra_final (R0, R1, R1f, R2, R3, R3f)."""
    gold = load_fb150()
    chunks = load_audit_chunks(chunk_method, "eval_84")
    client = RemoteGPUClient(load_remote_gpu_url(remote_url)) if mode == "live" else None
    dense_mat, emb_dir = load_or_rebuild_audit_dense(
        EMB_AUDIT_DIR / chunk_method / "eval_84",
        chunks,
        rebuild=rebuild_embeddings,
        local_out_dir=version_dir / "work" / f"emb_{chunk_method}_eval_84",
        client=client,
    )

    subq_snap = SNAPSHOTS_DIR / "fb150_subqueries.json"
    qvec_snap = SNAPSHOTS_DIR / "query_vectors_fb150.pkl"
    qwen_snap = SNAPSHOTS_DIR / "qwen_scores_fb150.jsonl"

    qpayload = ensure_fb150_query_vectors(gold, subq_snap, qvec_snap, mode=mode, client=client, force_live=(mode == "live" and not qvec_snap.exists()))
    q_mat = qpayload["dense"]
    sub_map = qpayload["sub"]

    qwen_store = QwenScoreStore(qwen_snap, mode=mode, client=client, seed_paths=seed_qwen_paths)
    log.config({"chunk store": chunk_method, "questions": len(gold), "chunks": f"{len(chunks):,}", "stores": "single (the right report) and shared (all 84 PDFs)",
                "stages": "R0 dense | R1 Qwen3 order of the first 20 | R1f Qwen3 fused (RRF) | R2 dense + sub-queries (RRF 2:1) | R3 R2 + Qwen3 | R3f R2 + Qwen3 fused",
                "scored at": "k = 6 (strict: a page counts when it holds >= 30 % of the chunk's tokens)"})
    log.inputs({"gold": FB150_GOLD, "sub-queries snapshot": subq_snap, "query vectors snapshot": qvec_snap, "rerank scores snapshot": qwen_snap,
                "chunk ids": emb_dir / "chunk_ids.json"})

    all_metrics: Dict[str, Any] = {"version_id": version_id, "method": chunk_method, "chunks": len(chunks), "stores": {}}
    per_q_by_stage: Dict[str, List[Dict[str, Any]]] = {}
    used_pairs: List[Tuple[str, str]] = []

    for store_name in ("single", "shared"):
        r0_ord = dense_retrieve_orders(dense_mat, chunks, q_mat, gold, store=store_name, top_n=200)
        r2_ord = rrf_orders_weighted(dense_mat, chunks, q_mat, sub_map, gold, store=store_name, top_n=200)
        r1_ord, r1f_ord, r1_stats, p1 = rerank_fb150_stage(r0_ord, chunks, gold, qwen_store, pool=20)
        r3_ord, r3f_ord, r3_stats, p3 = rerank_fb150_stage(r2_ord, chunks, gold, qwen_store, pool=20)
        used_pairs.extend(p1)
        used_pairs.extend(p3)

        stage_map = [
            ("R0", r0_ord, None),
            ("R1", r1_ord, r1_stats),
            ("R1f", r1f_ord, r1_stats),
            ("R2", r2_ord, None),
            ("R3", r3_ord, r3_stats),
            ("R3f", r3f_ord, r3_stats),
        ]
        st_out: Dict[str, Any] = {}
        for sname, ords, rstats in stage_map:
            summ, rows = eval_fb150_rankings(ords, chunks, gold, primary_k=6)
            if rstats:
                summ["rerank"] = rstats
            st_out[sname] = summ
            if store_name == "single":
                per_q_by_stage[sname] = rows
        all_metrics["stores"][store_name] = st_out

    log.section("per question, store single (rank = first strict hit, compl6 = every evidence page in the first 6)")
    log_single_stages(log, per_q_by_stage)
    log.section("cache use")
    log.cache("rerank pairs (Qwen3)", qwen_store)
    for store_name, st_out in all_metrics["stores"].items():
        log_fb150_summary(log, st_out, title=f"summary, store {store_name}")

    # Optional uncached latency & cache-parity check (live mode)
    timing_report = None
    if mode == "live" and timing_sample > 0 and client is not None:
        r2_single = rrf_orders_weighted(dense_mat, chunks, q_mat, sub_map, gold, store="single", top_n=200)
        lat_s: List[float] = []
        max_delta = 0.0
        for qi in range(min(timing_sample, len(gold))):
            q_txt = gold[qi]["question"]
            pairs_q = [(q_txt, chunks[int(idx)]["text"]) for idx in r2_single[qi][:20]]
            t0 = time.perf_counter()
            live_sc = client.rerank(pairs_q, batch_size=128)
            lat_s.append(time.perf_counter() - t0)
            for (qq, pp), sc in zip(pairs_q, live_sc):
                max_delta = max(max_delta, abs(sc - qwen_store.get(qq, pp)))
        timing_report = {
            "sample_n": len(lat_s),
            "rerank_mean_s": round(float(np.mean(lat_s)), 3),
            "rerank_median_s": round(float(np.median(lat_s)), 3),
            "rerank_p90_s": round(float(np.percentile(lat_s, 90)), 3),
            "cache_parity_max_abs_delta": round(max_delta, 6),
        }
        all_metrics["live_timing"] = timing_report

    if mode == "live" and save_snapshot:
        n_saved = qwen_store.save_subset(used_pairs, qwen_snap)
        print(f"  [SNAPSHOT] Saved {n_saved:,} Qwen3 pairs -> {qwen_snap}", flush=True)

    # Save results (live without --save-snapshot writes to live_<ts> to keep canonical results untouched)
    out_dir = version_dir / "results" if (mode == "replay" or save_snapshot) else (version_dir / "results" / f"live_{int(time.time())}")
    out_dir.mkdir(parents=True, exist_ok=True)
    prev = out_dir / "metrics.json"
    if "live_timing" not in all_metrics and prev.exists():  # a replay has no clock: keep the wall-clock timing the last live run measured
        old_timing = json.loads(prev.read_text(encoding="utf-8")).get("live_timing")
        if old_timing:
            all_metrics["live_timing"] = old_timing
    (out_dir / "metrics.json").write_text(json.dumps(all_metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    for sname, rows in per_q_by_stage.items():
        with open(out_dir / f"per_question_{sname}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    cfg = json.loads((version_dir / "config.json").read_text(encoding="utf-8"))
    write_manifest(
        out_dir / "run_manifest.json",
        version_id=version_id,
        track="single_doc",
        mode=mode,
        config=cfg,
        inputs={
            "gold": FB150_GOLD,
            "subqueries_snapshot": subq_snap,
            "chunk_method": chunk_method,
            "emb_chunk_ids": emb_dir / "chunk_ids.json",
            "qwen_snapshot": qwen_snap,
        },
        outputs={"metrics": str(out_dir / "metrics.json")},
        extra={"live_timing": timing_report},
    )

    s_single = all_metrics["stores"]["single"]
    print(f"[{version_id} | {mode}] Single-doc FB150 summary:", flush=True)
    for sname in ("R0", "R1", "R2", "R3", "R3f"):
        st = s_single[sname]["strict_metric"]
        pm = s_single[sname]["paper_metric"]
        cx = s_single[sname]["context_metric"]
        print(
            f"  {sname:3s}: std R@6={pm['std_R@6']:5.2f} | strict R@6={st['strict_R@6']:5.2f} "
            f"compl@6={st['compl@6']:5.2f} MRR@10={st['MRR@10']:.4f} | ctxU50={cx['ctx_union_50']:5.2f}",
            flush=True,
        )
    canon_path = version_dir / "results" / "metrics.json"
    if mode == "live" and not save_snapshot and canon_path.exists():
        ref = json.loads(canon_path.read_text(encoding="utf-8"))["stores"]["single"]["R3f"]["strict_metric"]
        cur = s_single["R3f"]["strict_metric"]
        print(
            f"  [Δ vs replay snapshot R3f] strict R@6: {cur['strict_R@6'] - ref['strict_R@6']:+.2f} pp | "
            f"compl@6: {cur['compl@6'] - ref['compl@6']:+.2f} pp",
            flush=True,
        )
    return all_metrics
