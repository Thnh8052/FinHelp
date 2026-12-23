"""Shared Multi-Doc (Gold v2 200 / heldout_50) retrieval runner supporting v0 -> v4.

Directly reuses production backend/app/modules/retrieval/hybrid_search.py (HybridSearchService,
bm25_scores, dense_bm25_order, excerpt_tokens, windows, round_robin_merge, allocate, allocate_planned)
and backend/app/modules/query_router/ (catalog_route.r5, planner.PlanItem, expand_plan) so v4 matches
the production code line-for-line (company matching of main 6940a2f; R5 repair = one question lane per missed named doc, the "full R5"
with renamed sub-queries being removed 30/11/2026 after +0/-2 on Gold v2), while v0/v1/v2/v3
replay the historical settings on the same Gold v2 split. Company matching (r5) and the R5 repair are the production code in v2/v3/v4
alike: only the settings and the chunk store differ between them.

Supports both:
  --mode replay : 0 API, 0 GPU (reads versions/_shared/snapshots/* -> 100% identical numbers)
  --mode live   : calls REMOTE_GPU_URL (/embed, /rerank), optionally saves snapshot (--save-snapshot)
                  and measures uncached wall-clock latency + cache parity (--timing-sample N)
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import pickle
import sys
import time
import types
from collections import Counter
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

MULTI_DIR = Path(__file__).resolve().parent
VERSIONS_DIR = MULTI_DIR.parent
if str(VERSIONS_DIR) not in sys.path:
    sys.path.insert(0, str(VERSIONS_DIR))

from _shared.datasets import (
    BACKEND_DIR,
    EMB_AUDIT_DIR,
    EXP_DIR,
    SNAPSHOTS_DIR,
    V2_CATALOG,
    V2_GOLD,
    load_audit_chunks,
    load_catalog_v2,
    load_gold_v2,
    load_l2_dense,
    nd,
    sha256_file,
)
from _shared.gpu_client import QwenScoreStore, RemoteGPUClient, load_or_rebuild_audit_dense, load_remote_gpu_url, sha1
from _shared.manifest import write_manifest
from _shared.runlog import NullLog, RunLog, fmt_multi_row
from _shared.metrics import GoldV2Store, doc_routing, eval_gold_v2_question, summarize_gold_v2

WRONG_PLAN_SETS = ("k3_u0", "k3_u1", "k3_u2", "k3_u3", "k4", "k5")

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _load_qwen_tok():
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


QWEN_TOK = _load_qwen_tok()


class InMemoryIndex:
    def __init__(self, dense: np.ndarray, chunks: Sequence[Dict[str, Any]], by_doc: Dict[str, np.ndarray]):
        self.dense, self.chunks, self.by_doc = dense, chunks, by_doc

    async def search_vectors(self, vectors, notebook_id, document_id=None, limit=5, per_vector_documents=None):
        out = []
        for v, docs in zip(vectors, per_vector_documents):
            idx = np.concatenate([self.by_doc[d] for d in docs if d in self.by_doc])
            if len(idx) == 0:
                out.append([])
                continue
            qv = np.asarray(v, dtype=np.float32)
            qv = qv / max(1e-12, float(np.linalg.norm(qv)))
            s = self.dense[idx] @ qv
            k = min(limit, len(s))
            top = np.argsort(-s, kind="stable")[:k]
            out.append([{"chunk_id": self.chunks[int(idx[i])]["chunk_id"], "score": float(s[i])} for i in top])
        return out


class InMemoryChunkRepo:
    def __init__(self, chunks: Sequence[Dict[str, Any]], by_doc: Dict[str, np.ndarray]):
        self.chunks = chunks
        self.by_doc = by_doc
        self.by_id = {c["chunk_id"]: c for c in chunks}

    async def get_text_by_document(self, document_ids):
        return {
            d: {self.chunks[int(i)]["chunk_id"]: (self.chunks[int(i)]["text"], self.chunks[int(i)]["token_count"]) for i in self.by_doc[d]}
            for d in document_ids
            if d in self.by_doc
        }

    async def get_chunks_by_ids(self, ids):
        return [
            types.SimpleNamespace(
                chunk_id=i,
                document_id=nd(self.by_id[i]["doc_id"]),
                page=(self.by_id[i]["source_pages"][0] if self.by_id[i].get("source_pages") else 1),
                section=self.by_id[i].get("section"),
                chunk_type=("table" if self.by_id[i].get("has_tbl") else "text"),
                token_count=self.by_id[i].get("token_count", 0),
                content=self.by_id[i]["text"],
                concept_ids=[],
            )
            for i in ids
            if i in self.by_id
        ]


class QueryVectorStore:
    """Replay/live BGE-M3 query vector cache."""

    def __init__(self, snap_path: Path, *, mode: str = "replay", client: Optional[RemoteGPUClient] = None, seed_path: Optional[Path] = None):
        self.snap_path = snap_path
        self.mode = mode
        self.client = client
        self.cache: Dict[str, np.ndarray] = {}
        if snap_path.exists():
            for k, v in pickle.loads(snap_path.read_bytes()).items():
                self.cache[k] = np.asarray(v, dtype=np.float32)
        if mode == "live" and seed_path and seed_path.exists() and seed_path != snap_path:
            for k, v in pickle.loads(seed_path.read_bytes()).items():
                self.cache.setdefault(k, np.asarray(v, dtype=np.float32))
        self.used_texts: set[str] = set()

    def ensure_texts(self, texts: Sequence[str], *, force_live: bool = False) -> int:
        uniq = list(dict.fromkeys(t for t in texts if t))
        self.used_texts.update(uniq)
        todo = [t for t in uniq if force_live or t not in self.cache]
        if not todo:
            return 0
        if self.mode == "replay":
            raise RuntimeError(f"Replay snapshot missing {len(todo)} query vectors in {self.snap_path}. Run --mode live --save-snapshot first.")
        if self.client is None:
            raise RuntimeError("RemoteGPUClient required to embed queries")
        vecs = self.client.embed(todo, max_length=512, batch_size=32)
        for t, v in zip(todo, vecs):
            self.cache[t] = v.astype(np.float32)
        return len(todo)

    async def embed_queries(self, texts: Sequence[str]) -> List[List[float]]:
        self.ensure_texts(texts)
        return [np.asarray(self.cache[t], dtype=np.float32).tolist() for t in texts]

    def save_used(self) -> int:
        self.snap_path.parent.mkdir(parents=True, exist_ok=True)
        existing = pickle.loads(self.snap_path.read_bytes()) if self.snap_path.exists() else {}
        for t in self.used_texts:
            if t in self.cache:
                existing[t] = self.cache[t]
        self.snap_path.write_bytes(pickle.dumps(existing, protocol=pickle.HIGHEST_PROTOCOL))
        return len(existing)


class SnapshotReranker:
    """Drop-in QwenRerankerService backed by QwenScoreStore (replay/live) with exact pair & token accounting."""

    def __init__(self, store: QwenScoreStore, *, force_live: bool = False):
        self.store = store
        self.force_live = force_live
        self.used_pairs: List[Tuple[str, str]] = []
        self._cur_work: ContextVar = ContextVar("rerank_work", default=None)

    def reset_work(self) -> Dict[str, Any]:
        d = {"asked_pairs": 0, "asked_tokens": 0, "live_sec": 0.0}
        self._cur_work.set(d)
        return d

    async def score_pairs(self, pairs: Sequence[Tuple[str, str]]) -> List[float]:
        uniq = list(dict.fromkeys(pairs))
        self.used_pairs.extend(uniq)
        w = self._cur_work.get()
        if w is not None:
            w["asked_pairs"] += len(uniq)
            w["asked_tokens"] += sum(min(8192, QWEN_TOK(q) + QWEN_TOK(p) + 40) for q, p in uniq)
        t0 = time.perf_counter()
        if self.force_live and self.store.client is not None:
            sc_map = dict(zip(uniq, await asyncio.to_thread(self.store.client.rerank, uniq, batch_size=128)))
            if w is not None:
                w["live_sec"] += time.perf_counter() - t0
            return [sc_map[p] for p in pairs]
        await asyncio.to_thread(self.store.ensure_pairs, uniq)
        if w is not None:
            w["live_sec"] += time.perf_counter() - t0
        return [self.store.get(q, p) for q, p in pairs]


def _make_hybrid_service(HS, index, repo, qvecs, reranker):
    """Instantiate production HybridSearchService without live MongoDB/Qdrant connections."""
    svc = object.__new__(HS.HybridSearchService)
    svc.chunk_repo = repo
    svc.retriever = index
    svc.embedder = qvecs
    svc.reranker = reranker
    svc._qwen = {}
    return svc


def production_cards(catalog: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """The cards R5 reads, built exactly as production builds them (app/modules/chat/scope.catalog_card) from each filing's metadata
    (company, fiscal year, period end, years covered). Before 01/12/2026 the ladder passed the raw catalog `card`, which has no year, so R5
    named every filing of a company (v2-v4 searched extra documents)."""
    from app.modules.chat.scope import catalog_card
    from app.modules.documents.document import DocumentMetadata, DocumentRecord

    fields = set(DocumentMetadata.model_fields)
    out = {}
    for d, row in catalog.items():
        meta = {k: v for k, v in (row.get("meta") or {}).items() if k in fields and v is not None}
        rec = DocumentRecord(document_id=d, notebook_id="nb", file_name=row.get("doc") or d, file_size_bytes=0, file_path=d,
                             metadata=DocumentMetadata(**meta))
        out[d] = catalog_card(rec)
    return out


def r5_repair_plan(items: List[Tuple[str, List[str]]], named: List[str], query: str, scope_ids: List[str]) -> List[Tuple[str, List[str]]]:
    """Simple FB3 R5 repair (v2): fill empty doc lists with named docs, and add a question lane for any missed named doc."""
    out = [(q, docs or named) for q, docs in items]
    searched = {d for _, docs in out for d in (docs or scope_ids)}
    for d in named:
        if d not in searched:
            out.append((query, [d]))
            searched.add(d)
    return out


def _apply_settings(settings, overrides: Dict[str, Any]) -> Dict[str, Any]:
    old = {k: getattr(settings, k) for k in overrides}
    for k, v in overrides.items():
        setattr(settings, k, v)
    return old


async def run_multidoc_version_async(*, log_path: Optional[Path] = None, **kw: Any) -> Dict[str, Any]:
    """Runs `_run_multidoc` with a detailed run log (runlog.RunLog): `log_path`, else <version_dir>/results/run.log (run_live.log for a live run
    that does not save the snapshot); no log when neither is given (in-memory runs of stability_3runs)."""
    vd = kw.get("version_dir")
    if log_path is None and vd is not None:
        log_path = vd / "results" / ("run_live.log" if kw.get("mode") == "live" and not kw.get("save_snapshot") else "run.log")
    if log_path is None:
        return await _run_multidoc(log=NullLog(), **kw)
    with RunLog(log_path, kw["version_id"], kw["mode"]) as log:
        return await _run_multidoc(log=log, **kw)


async def _run_multidoc(
    *,
    log: Any,
    version_dir: Optional[Path],
    version_id: str,
    variant: str,
    chunk_method: str,
    mode: str,
    remote_url: str = "",
    save_snapshot: bool = False,
    timing_sample: int = 0,
    plans_path: Optional[Path] = None,
    plan_selector: Optional[Any] = None,
    question_ids: Optional[Sequence[str]] = None,
    seed_caches: bool = True,
    rebuild_embeddings: bool = False,
    overrides: Optional[Dict[str, Any]] = None,
    r5_lane: bool = True,
    v1_lanes: str = "plan",
    trace: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run one of the 5 Multi-Doc ladder versions:
      - v0_shared_no_planner (runs both v0a_dense and v0b_dense_qwen)
      - v1_planner_baseline  (dense | item-fus8 | rr6, no BM25, no R5)
      - v2_planner_q13af_rel50 (Q13af + R5 simple + Hybrid 0.7/0.3 + Qwen top-15 no-window + rel50 + 8192 stored)
      - v3_tk49_prod         (Docling fixed st1024 + TK-49: KH-18 R5, window top-15 >600 tok, rel20, q_lane_per_doc, 13k cl100k)
      - v4_winrank10_chandra (st1024_chandra parsed at 9bab31e + winrank K=10, exact production defaults)
    and, for the one-factor steps (steps/run_steps.py):
      - backend: the production path with `overrides` (settings) as given; `r5_lane` False searches the plan as written (no R5 lane)
      - v1_planner_baseline with `v1_lanes` "question_scope" (the question in every selected document, no planner) or
        "question_planned" (the question in the documents the planner chose, no sub-queries)
    mode "probe": replay from the snapshot + historical caches, counting the rerank pairs still missing (scored 0.0) instead of failing.
    """
    os.chdir(BACKEND_DIR)
    from app.core.config import settings
    from app.modules.query_router.catalog_route import r5
    from app.modules.query_router.planner import PlanItem, expand_plan
    from app.modules.retrieval import hybrid_search as HS
    from app.modules.retrieval.fusion import fuse_with_rerank, round_robin_merge
    from app.modules.retrieval.term_cache import TERMS

    gold_all = load_gold_v2()
    if question_ids is not None:
        id_set = set(question_ids)
        gold = [q for q in gold_all if q["financebench_id"] in id_set]
    else:
        gold = gold_all

    catalog = load_catalog_v2()
    cards = production_cards(catalog)
    doc_to_company = {d: (v.get("meta") or {}).get("company_name") or "" for d, v in catalog.items()}

    chunks = load_audit_chunks(chunk_method, "heldout_50")
    client = RemoteGPUClient(load_remote_gpu_url(remote_url)) if mode == "live" else None
    local_emb_out = (version_dir / "work" / f"emb_{chunk_method}_heldout_50") if version_dir else None
    dense_mat, emb_dir = load_or_rebuild_audit_dense(
        EMB_AUDIT_DIR / chunk_method / "heldout_50",
        chunks,
        rebuild=rebuild_embeddings,
        local_out_dir=local_emb_out,
        client=client,
    )

    by_doc_list: Dict[str, List[int]] = {}
    for i, c in enumerate(chunks):
        by_doc_list.setdefault(nd(c["doc_id"]), []).append(i)
    by_doc = {d: np.asarray(v, dtype=np.int32) for d, v in by_doc_list.items()}

    eval_store = GoldV2Store(chunks)
    plans_snap = plans_path or (SNAPSHOTS_DIR / "gold_v2_plans.json")
    plans_raw = json.loads(plans_snap.read_text(encoding="utf-8"))
    plans_dict = plan_selector(plans_raw) if plan_selector else plans_raw["plans"]

    qvec_snap = SNAPSHOTS_DIR / "query_vectors_gold_v2.pkl"
    qwen_snap = SNAPSHOTS_DIR / "qwen_scores_gold_v2.jsonl"

    old_qv = EXP_DIR / "outputs" / "retrieval_audit" / "cache" / "gold_v2_query_vectors.pkl" if seed_caches else None
    old_qw = (EXP_DIR / "outputs" / "retrieval_audit" / "cache" / "gold_v2_qwen_scores.jsonl",) if seed_caches else ()
    qvecs = QueryVectorStore(qvec_snap, mode="live" if mode == "probe" else mode, client=client, seed_path=old_qv)
    qwen_store = QwenScoreStore(qwen_snap, mode=mode, client=client, seed_paths=old_qw, auto_flush=save_snapshot)
    reranker = SnapshotReranker(qwen_store, force_live=False)

    log.config({"variant": variant, "chunk store": chunk_method, "questions": f"{len(gold)} ({sum(1 for q in gold if q.get('required_docs'))} scored)",
                "chunks": f"{len(chunks):,} in {len(by_doc)} documents", "R5 lane": r5_lane, "v1 lanes": v1_lanes,
                "settings given": overrides or "(the version's own)", "historical caches": seed_caches})
    log.inputs({"gold": V2_GOLD, "catalog": V2_CATALOG, "plans snapshot": plans_snap, "chunk ids": emb_dir / "chunk_ids.json",
                "query vectors snapshot": qvec_snap, "rerank scores snapshot": qwen_snap,
                **{f"wrong plans {n}": EXP_DIR / "outputs" / "gold_v2" / f"plans_wrong_{n}.json" for n in WRONG_PLAN_SETS}})
    plan_log: Dict[str, str] = {}  # per question: the plan's searches and what R5 named / added (logged with the question)

    def _build_repaired_items(q: Dict[str, Any], plan_raw: List[Dict[str, Any]]) -> List[Any]:
        """KH-18 R5 repair as in production (retrieval_step.retrieve_for_scope): empty doc lists take the named docs, and each named doc the
        plan misses gets one search with the question. The "full R5" with renamed sub-queries was removed 30/11/2026 (+0/-2 on Gold v2)."""
        plan_txt = "; ".join(f"'{p['query'][:60]}' -> {[nd(d) for d in p['docs']] or 'all'}" for p in plan_raw)
        if not r5_lane:
            plan_log.setdefault(q["financebench_id"], f"plan: {plan_txt} | R5 off")  # first call = the real plan (later: wrong-plan sets)
            return [PlanItem(p["query"], [nd(d) for d in p["docs"]]) for p in plan_raw]
        ws = [nd(d) for d in q["workspace"]]
        query = q["question"]
        named = r5(query, ws, {d: cards[d] for d in ws}) or []
        repaired = r5_repair_plan([(p["query"], [nd(d) for d in p["docs"]]) for p in plan_raw], named, query, ws)
        added = [docs[0] for _, docs in repaired[len(plan_raw):]]
        plan_log.setdefault(q["financebench_id"], f"plan: {plan_txt} | R5 named {named or 'nothing'}" + (f", question lane added for {added}" if added else ""))
        return [PlanItem(qq, docs) for qq, docs in repaired]

    # Pre-embed all needed queries (batch once -> fast on remote GPU)
    needed_q: List[str] = [q["question"] for q in gold]
    for q in gold:
        p_raw = (plans_dict.get(q["financebench_id"]) or {}).get("plan") or []
        for item in p_raw:
            if item.get("query"):
                needed_q.append(item["query"])
        if p_raw and variant not in ("v0_shared_no_planner", "v1_planner_baseline"):
            for it in _build_repaired_items(q, p_raw):
                if it.query:
                    needed_q.append(it.query)
    n_new_q = qvecs.ensure_texts(needed_q)
    log.info(f"  cache query vectors: from cache {len(set(needed_q)) - n_new_q:,} | embedded on GPU {n_new_q:,} | snapshot {len(qvecs.cache):,}")
    if n_new_q:
        print(f"  [{version_id}] Embedded {n_new_q} new queries via REMOTE_GPU_URL", flush=True)
        if mode == "live" and save_snapshot:
            qvecs.save_used()

    index = InMemoryIndex(dense_mat, chunks, by_doc)
    repo = InMemoryChunkRepo(chunks, by_doc)
    svc = _make_hybrid_service(HS, index, repo, qvecs, reranker)

    import tiktoken
    _cl100k_enc = tiktoken.get_encoding("cl100k_base")
    _hdr_tok = settings.EXCERPT_HEADER_TOKENS

    def _cl100k_total(cids: Sequence[str]) -> int:
        return int(sum(len(_cl100k_enc.encode(repo.by_id[cid]["text"], disallowed_special=())) + _hdr_tok for cid in cids if cid in repo.by_id))

    # ------------------------------------------------------------------ Run chosen architecture variant
    TERMS.clear()

    async def run_one_v0(q: Dict[str, Any], use_qwen: bool) -> Dict[str, Any]:
        ws = [nd(d) for d in q["workspace"]]
        query = q["question"]
        work = reranker.reset_work()
        vecs = await qvecs.embed_queries([query])
        hits = (await index.search_vectors(vecs, "nb", ws, limit=20, per_vector_documents=[ws]))[0]
        pre = [h["chunk_id"] for h in hits]
        if use_qwen and pre:
            sc_list = await reranker.score_pairs([(query, repo.by_id[cid]["text"]) for cid in pre])
            order = [cid for _, cid in sorted(zip(sc_list, pre), key=lambda x: -x[0])]
            head = pre
        else:
            order = pre
            head = []
        # Top-6 within 8,192 stored tokens (no-planner baseline)
        chosen: List[str] = []
        used_tok = 0
        for cid in order:
            t = repo.by_id[cid]["token_count"]
            if chosen and (len(chosen) >= 6 or used_tok + t > 8192):
                break
            chosen.append(cid)
            used_tok += t
        lanes = [{"query": query, "pre": pre, "head": head, "post": order}]
        ev = eval_gold_v2_question(q, eval_store, chosen, lanes, doc_to_company=doc_to_company)
        return _pack_row(q, "shared_no_planner", -1, chosen, _cl100k_total(chosen), work, ev, docs=ws)

    async def run_one_v1(q: Dict[str, Any]) -> Dict[str, Any]:
        """Old baseline planner: dense | item-fus8 | rr6 (no BM25, no R5 repair, RRF fusion top-8, hard rr6)."""
        ws = [nd(d) for d in q["workspace"]]
        plan_raw = (plans_dict.get(q["financebench_id"]) or {}).get("plan") or []
        work = reranker.reset_work()
        if not plan_raw and v1_lanes != "question_scope":
            ev = eval_gold_v2_question(q, eval_store, [], [], doc_to_company=doc_to_company)
            return _pack_row(q, "empty_plan", 0, [], 0, work, ev)

        if v1_lanes == "question_scope":  # no planner: the question in every selected document
            plan_items = [PlanItem(q["question"], list(ws))]
        elif v1_lanes == "question_planned":  # the planner's documents, searched with the question (no sub-queries)
            plan_items = [PlanItem(q["question"], list(dict.fromkeys(nd(d) for p in plan_raw for d in (p["docs"] or q["workspace"]))))]
        else:
            plan_items = [PlanItem(p["query"], [nd(d) for d in p["docs"]]) for p in plan_raw]
        items = expand_plan(plan_items, ws, limit=8)
        vecs = await qvecs.embed_queries([it.query for it in items])
        ranked = await index.search_vectors(vecs, "nb", ws, limit=20, per_vector_documents=[it.document_ids for it in items])
        lanes_out: List[Dict[str, Any]] = []
        fused_lists: List[List[str]] = []
        for it, hits in zip(items, ranked):
            pre = [h["chunk_id"] for h in hits[:20]]
            head = pre[:8]
            if head:
                sc_list = await reranker.score_pairs([(it.query, repo.by_id[cid]["text"]) for cid in head])
                fused = fuse_with_rerank(head, sc_list) + pre[8:]
            else:
                fused = pre
            fused_lists.append(fused)
            lanes_out.append({"query": it.query, "pre": pre, "head": head, "post": fused})
        chosen = round_robin_merge(fused_lists, 6)
        ev = eval_gold_v2_question(q, eval_store, chosen, lanes_out, doc_to_company=doc_to_company)
        return _pack_row(q, "planner_v1", len(plan_raw), chosen, _cl100k_total(chosen), work, ev, docs=_searched_docs(items, ws))

    async def run_all_backend(overrides: Dict[str, Any], *, workers: int = 1) -> List[Dict[str, Any]]:
        """Execute v2 / v3 / v4 via production HybridSearchService.retrieve_planned with exact settings overrides."""
        cap_var: ContextVar = ContextVar("cap_lanes", default=None)
        real_rerank = svc._rerank_items

        async def _capture_rerank(plan_it, rankings, scores, top_n, extra=()):
            lanes_res, extra_res = await real_rerank(plan_it, rankings, scores, top_n, extra)
            buf = cap_var.get()
            if buf is not None:
                for it, pre, (post, sc) in zip(plan_it, rankings, lanes_res):
                    lane = {"query": it.query, "pre": list(pre), "head": list(pre[:top_n]), "post": list(post)}
                    if trace is not None:  # score_trace.py: the scores behind every decision
                        lane.update(docs=list(it.document_ids), qwen=dict(sc), dense={c: scores.get(c) for c in pre})
                    buf.append(lane)
            return lanes_res, extra_res

        real_alloc = HS.allocate_planned
        alloc_var: ContextVar = ContextVar("alloc", default=None)

        def _capture_alloc(lanes, tokens, max_chunks, max_tokens):
            out = real_alloc(lanes, tokens, max_chunks, max_tokens)
            buf = alloc_var.get()
            if buf is not None:
                buf.update(tokens={c: tokens.get(c, 0) for r, _ in lanes for c in r}, max_chunks=max_chunks, max_tokens=max_tokens, chosen=list(out))
            return out

        old = _apply_settings(settings, overrides)
        log.config({k: getattr(settings, k) for k in sorted(type(settings).model_fields) if k.startswith(("MULTIDOC_", "RERANK_"))}, title="effective retrieval settings (production code, these values)")
        TERMS.clear()
        await svc._term_counts(list(by_doc.keys()))
        svc._rerank_items = _capture_rerank
        HS.allocate_planned = _capture_alloc
        sem = asyncio.Semaphore(workers if mode == "live" else 1)

        async def _one(q: Dict[str, Any]) -> Dict[str, Any]:
            ws = [nd(d) for d in q["workspace"]]
            query = q["question"]
            plan_raw = (plans_dict.get(q["financebench_id"]) or {}).get("plan") or []
            work = reranker.reset_work()
            if not plan_raw:
                ev = eval_gold_v2_question(q, eval_store, [], [], doc_to_company=doc_to_company)
                return _pack_row(q, "empty_plan", 0, [], 0, work, ev)
            items = _build_repaired_items(q, plan_raw)
            cap_lanes: List[Dict[str, Any]] = []
            tok_cap = cap_var.set(cap_lanes)
            alloc_buf: Dict[str, Any] = {}
            tok_alloc = alloc_var.set(alloc_buf)
            HS.SEARCH_PARTS.set({})
            HS.SEARCH_COUNTS.set({})
            try:
                async with sem:
                    found = await svc.retrieve_planned(query, items, "nb", ws)
            finally:
                cap_var.reset(tok_cap)
                alloc_var.reset(tok_alloc)
            chosen = [c["chunk_id"] for c in found]
            if trace is not None:
                trace[q["financebench_id"]] = {"lanes": cap_lanes, "alloc": alloc_buf, "chosen": chosen,
                                               "settings": {"rel": settings.MULTIDOC_REL_THRESHOLD, "keep": settings.MULTIDOC_QUESTION_KEEP,
                                                            "top_n": settings.MULTIDOC_RERANK_TOP_N}}
            ev = eval_gold_v2_question(q, eval_store, chosen, cap_lanes, doc_to_company=doc_to_company)
            return _pack_row(q, "planner", len(plan_raw), chosen, _cl100k_total(chosen), work, ev, docs=_searched_docs(items, ws))

        try:
            return list(await asyncio.gather(*(_one(q) for q in gold)))
        finally:
            svc._rerank_items = real_rerank
            HS.allocate_planned = real_alloc
            _apply_settings(settings, old)

    # Dispatch by variant
    step_overrides = dict(overrides or {})
    overrides = {}
    if variant == "v0_shared_no_planner":
        rows_a = [await run_one_v0(q, use_qwen=False) for q in gold]
        rows_b = [await run_one_v0(q, use_qwen=True) for q in gold]
        metrics_out = {
            "version_id": version_id,
            "method": chunk_method,
            "variants": {
                "v0a_dense": summarize_gold_v2(rows_a),
                "v0b_dense_qwen": summarize_gold_v2(rows_b),
            },
        }
        per_q_files = {"per_question_v0a_dense.jsonl": rows_a, "per_question_v0b_dense_qwen.jsonl": rows_b}
    else:
        if variant == "v1_planner_baseline":
            log.config({"first stage": "BGE-M3 dense per (item, document), expand_plan limit 8", "rerank": "Qwen3 head 8, RRF fusion with dense",
                        "selection": "round robin, 6 chunks", "lanes": v1_lanes}, title="v1 search (historical code)")
            for q in gold:
                p_raw = (plans_dict.get(q["financebench_id"]) or {}).get("plan") or []
                plan_log[q["financebench_id"]] = "plan: " + ("; ".join(f"'{p['query'][:60]}' -> {[nd(d) for d in p['docs']] or 'all'}" for p in p_raw) or "EMPTY")
            rows = [await run_one_v1(q) for q in gold]
        elif variant == "backend":
            if not step_overrides:
                raise ValueError("variant 'backend' needs its settings (overrides)")
            overrides = step_overrides
            rows = await run_all_backend(overrides)
        elif variant == "v2_planner_q13af_rel50":
            overrides = {
                "MULTIDOC_RERANK_TOP_N": 15,
                "MULTIDOC_REL_THRESHOLD": 0.5,
                "MULTIDOC_MIN_CHUNKS": 10,
                "MULTIDOC_PLANNED_MAX_TOKENS": 8192,
                "MULTIDOC_TOKEN_UNIT": "stored",
                "RERANK_WINDOWS_ENABLED": False,
                "MULTIDOC_QUESTION_LANE_PER_DOC": False,
                "MULTIDOC_QUESTION_LANE_ALL": True,
            }
            rows = await run_all_backend(overrides)
        elif variant == "v3_tk49_prod":
            overrides = {
                "MULTIDOC_RERANK_TOP_N": 15,
                "MULTIDOC_REL_THRESHOLD": 0.2,
                "MULTIDOC_MIN_CHUNKS": 60,
                "MULTIDOC_PLANNED_MAX_TOKENS": 13000,
                "MULTIDOC_TOKEN_UNIT": "cl100k",
                "RERANK_WINDOWS_ENABLED": True,
                "RERANK_WINDOW_MIN_TOKENS": 600,
                "RERANK_WINDOW_TOP_K": 15,
                "MULTIDOC_QUESTION_LANE_PER_DOC": True,
                "MULTIDOC_QUESTION_LANE_ALL": True,
            }
            rows = await run_all_backend(overrides)
        elif variant == "v4_winrank10_chandra":
            # Exact production defaults from backend/app/core/config.py (the commit is in the manifest)
            overrides = {
                "MULTIDOC_RERANK_TOP_N": settings.MULTIDOC_RERANK_TOP_N,
                "MULTIDOC_REL_THRESHOLD": settings.MULTIDOC_REL_THRESHOLD,
                "MULTIDOC_MIN_CHUNKS": settings.MULTIDOC_MIN_CHUNKS,
                "MULTIDOC_PLANNED_MAX_TOKENS": settings.MULTIDOC_PLANNED_MAX_TOKENS,
                "MULTIDOC_TOKEN_UNIT": settings.MULTIDOC_TOKEN_UNIT,
                "RERANK_WINDOWS_ENABLED": settings.RERANK_WINDOWS_ENABLED,
                "RERANK_WINDOW_MIN_TOKENS": settings.RERANK_WINDOW_MIN_TOKENS,
                "RERANK_WINDOW_TOP_K": settings.RERANK_WINDOW_TOP_K,
                "MULTIDOC_QUESTION_LANE_PER_DOC": settings.MULTIDOC_QUESTION_LANE_PER_DOC,
                "MULTIDOC_QUESTION_LANE_ALL": True,  # production until 23/12/2026; off in the product since (TRIED TK-42, TK-56)
            }
            rows = await run_all_backend(overrides)
        else:
            raise ValueError(f"Unknown variant: {variant}")

        metrics_out = {"version_id": version_id, "method": chunk_method, "summary": summarize_gold_v2(rows)}
        per_q_files = {"per_question.jsonl": rows}

        # Robustness to wrong plans (document level only, 0 GPU): the same routing on plans with one required document dropped (k3, four draws),
        # one swapped (k4), all swapped (k5); experiments/scripts/gold_v2/make_wrong_plans_v2.py
        def _docs_for(q: Dict[str, Any], plan_raw: List[Dict[str, Any]]) -> List[str]:
            ws = [nd(d) for d in q["workspace"]]
            if variant == "v1_planner_baseline":
                if v1_lanes == "question_scope":
                    return ws
                if not plan_raw:
                    return []
                if v1_lanes == "question_planned":
                    return list(dict.fromkeys(nd(d) for p in plan_raw for d in (p["docs"] or q["workspace"])))
                return _searched_docs([PlanItem(p["query"], [nd(d) for d in p["docs"]]) for p in plan_raw], ws)
            return _searched_docs(_build_repaired_items(q, plan_raw), ws) if plan_raw else []

        robust: Dict[str, Any] = {}
        for name in WRONG_PLAN_SETS:
            f = EXP_DIR / "outputs" / "gold_v2" / f"plans_wrong_{name}.json"
            if not f.exists():
                continue
            wrong = json.loads(f.read_text(encoding="utf-8"))["plans"]
            drows = [{"split": q["provenance"]["split"], "page": {}, "docs_required": [nd(d) for d in q["required_docs"]],
                      "docs_searched": _docs_for(q, (wrong.get(q["financebench_id"]) or {}).get("plan") or [])}
                     for q in gold if q.get("required_docs") and q["financebench_id"] in wrong]
            robust[name] = doc_routing(drows)["all"]
        if robust:
            metrics_out["summary"]["robustness_wrong_plans"] = robust

    # Optional uncached wall-clock latency & cache-parity check (live mode)
    timing_report = None
    if mode == "live" and timing_sample > 0 and client is not None and variant != "v0_shared_no_planner":
        live_rr = SnapshotReranker(qwen_store, force_live=True)
        svc_live = _make_hybrid_service(HS, index, repo, qvecs, live_rr)
        scored_qs = [q for q in gold if any("evidence_page_num" in e for e in (q.get("evidence") or []))][:timing_sample]
        lat_s: List[float] = []
        pairs_cnt: List[int] = []
        for q in scored_qs:
            t0 = time.perf_counter()
            if variant == "v1_planner_baseline":
                ws = [nd(d) for d in q["workspace"]]
                p_raw = (plans_dict.get(q["financebench_id"]) or {}).get("plan") or []
                if p_raw:
                    its = expand_plan([PlanItem(p["query"], [nd(d) for d in p["docs"]]) for p in p_raw], ws, limit=8)
                    vecs = await qvecs.embed_queries([it.query for it in its])
                    rk = await index.search_vectors(vecs, "nb", ws, limit=20, per_vector_documents=[it.document_ids for it in its])
                    prs = [(it.query, repo.by_id[h["chunk_id"]]["text"]) for it, hs in zip(its, rk) for h in hs[:8]]
                    if prs:
                        await live_rr.score_pairs(prs)
                        pairs_cnt.append(len(dict.fromkeys(prs)))
            else:
                ws = [nd(d) for d in q["workspace"]]
                p_raw = (plans_dict.get(q["financebench_id"]) or {}).get("plan") or []
                if p_raw:
                    its = _build_repaired_items(q, p_raw)
                    w = live_rr.reset_work()
                    old = _apply_settings(settings, overrides)
                    TERMS.clear()
                    try:
                        await svc_live.retrieve_planned(q["question"], its, "nb", ws)
                    finally:
                        _apply_settings(settings, old)
                    pairs_cnt.append(w["asked_pairs"])
            lat_s.append(time.perf_counter() - t0)

        # Check cache parity on first 64 unique pairs scored live
        sample_pairs = list(dict.fromkeys(reranker.used_pairs))[:64]
        live_check = client.rerank(sample_pairs, batch_size=64) if sample_pairs else []
        max_delta = max((abs(sc - qwen_store.get(qq, pp)) for (qq, pp), sc in zip(sample_pairs, live_check)), default=0.0)
        timing_report = {
            "sample_n": len(lat_s),
            "mean_s": round(float(np.mean(lat_s)), 3) if lat_s else None,
            "median_s": round(float(np.median(lat_s)), 3) if lat_s else None,
            "p90_s": round(float(np.percentile(lat_s, 90)), 3) if lat_s else None,
            "mean_pairs": round(float(np.mean(pairs_cnt)), 2) if pairs_cnt else 0.0,
            "cache_parity_max_abs_delta": round(max_delta, 6),
        }
        metrics_out["live_timing"] = timing_report

    # ------------------------------------------------------------------ detailed log: one line per question, cache use, summary
    for fname, rlist in per_q_files.items():
        log.section(f"per question: {fname} (PASS/FAIL = every evidence page in the chunks sent; lost = where a missing page was lost)")
        for r in rlist:
            log.question(fmt_multi_row(r))
            if r["id"] in plan_log and fname == "per_question.jsonl":
                log.detail(f"      {plan_log[r['id']]}")
    log.section("cache use")
    log.cache("rerank pairs (Qwen3)", qwen_store)
    prev_metrics = (version_dir / "results" / "metrics.json") if version_dir is not None else None
    kept_timing = json.loads(prev_metrics.read_text(encoding="utf-8")).get("live_timing") if prev_metrics and prev_metrics.exists() else None
    timing_txt = (f"{metrics_out['live_timing']} (measured now)" if metrics_out.get("live_timing")
                  else f"{kept_timing} (kept from the last live run)" if kept_timing else "not measured")
    for name, s in ([("summary", metrics_out["summary"])] if "summary" in metrics_out else list(metrics_out["variants"].items())):
        a, d, t, b, ls = s["all"], s["dev"], s["test"], s["budget"], s["loss_stage_pct"]
        dr = (s.get("doc_routing") or {}).get("all") or {}
        log.summary({
            # a subset run (stability_3runs: 30 test questions) leaves a split empty ({"n": 0})
            "page_compl all / dev / test": f"{a.get('page_compl_pct')}% ({a.get('page_compl_cnt')}) / {d.get('page_compl_pct', '-')}% / {t.get('page_compl_pct', '-')}%",
            "strict_compl / page_R / ctx_doc / ctx_slot": f"{a.get('strict_compl_pct')}% / {a.get('page_R_pct')}% / {a.get('ctx_doc_pct')}% / {a.get('ctx_slot_pct')}%",
            "documents: full / exact / extra per q / missing": f"{dr.get('full_pct')}% / {dr.get('exact_pct')}% / {dr.get('extra_docs_mean')} / {dr.get('missing_cnt')}",
            "wrong plans (% full)": {k: v.get("full_pct") for k, v in (s.get("robustness_wrong_plans") or {}).items()} or "-",
            "evidence funnel (% of pages)": ls,
            "behaviour questions": s["behavior_summary"],
            "cost per question": f"{b['mean_chunks']} chunks, {b['mean_ctx_cl100k']} cl100k tokens, {b['asked_pairs_mean']} rerank pairs",
            "live timing": timing_txt,
        }, title="summary" if name == "summary" else f"summary {name}")

    if mode == "live" and save_snapshot:
        n_qv = qvecs.save_used()
        n_qw = qwen_store.save_subset(reranker.used_pairs, qwen_snap)
        print(f"  [SNAPSHOT] Saved {n_qv:,} query vectors & {n_qw:,} Qwen3 pairs", flush=True)

    # Write results unless running in-memory for stability_3runs
    if version_dir is not None:
        out_dir = version_dir / "results" if (mode == "replay" or save_snapshot) else (version_dir / "results" / f"live_{int(time.time())}")
        out_dir.mkdir(parents=True, exist_ok=True)
        prev = out_dir / "metrics.json"
        if timing_report is None and prev.exists():  # a replay has no clock: keep the wall-clock timing the last live run measured
            old_timing = json.loads(prev.read_text(encoding="utf-8")).get("live_timing")
            if old_timing:
                metrics_out["live_timing"] = timing_report = old_timing
        (out_dir / "metrics.json").write_text(json.dumps(metrics_out, indent=2, ensure_ascii=False), encoding="utf-8")
        for fname, rlist in per_q_files.items():
            with open(out_dir / fname, "w", encoding="utf-8") as f:
                for r in rlist:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        cfg = json.loads((version_dir / "config.json").read_text(encoding="utf-8"))
        write_manifest(
            out_dir / "run_manifest.json",
            version_id=version_id,
            track="multi_doc",
            mode=mode,
            config=cfg,
            inputs={
                "gold": V2_GOLD,
                "catalog": V2_CATALOG,
                "plans_snapshot": plans_snap,
                "chunk_method": chunk_method,
                "emb_chunk_ids": emb_dir / "chunk_ids.json",
                "qwen_snapshot": qwen_snap,
            },
            outputs={"metrics": str(out_dir / "metrics.json")},
            extra={"live_timing": timing_report},
        )
        _print_multidoc_summary(version_id, mode, metrics_out)
        canon_path = version_dir / "results" / "metrics.json"
        if mode == "live" and not save_snapshot and canon_path.exists() and "summary" in metrics_out:
            ref = json.loads(canon_path.read_text(encoding="utf-8"))["summary"]
            cur = metrics_out["summary"]
            print(
                f"  [Δ vs replay snapshot] All: {cur['all']['page_compl_pct'] - ref['all']['page_compl_pct']:+.2f} pp | "
                f"Test: {cur['test']['page_compl_pct'] - ref['test']['page_compl_pct']:+.2f} pp",
                flush=True,
            )

    if version_dir is None:
        return {"metrics": metrics_out, "per_question": per_q_files, "missing_pairs": len(qwen_store.missing),
                "used_pairs": len(dict.fromkeys(reranker.used_pairs))}
    return metrics_out


def run_multidoc_cli(*, version_dir: Path, version_id: str, variant: str, chunk_method: str) -> None:
    import argparse

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=f"Run Multi-Doc {version_id} ({variant} / {chunk_method})")
    ap.add_argument("--mode", choices=("replay", "live"), default="replay")
    ap.add_argument("--url", default="", help="REMOTE_GPU_URL override (live mode)")
    ap.add_argument("--save-snapshot", action="store_true", help="Write query vectors & Qwen3 scores to _shared/snapshots/")
    ap.add_argument("--timing-sample", type=int, default=0, help="Run N uncached live questions for wall-clock timing & cache parity")
    ap.add_argument("--no-seed-cache", action="store_true", help="Ignore historical experiments/ caches when running live")
    ap.add_argument("--rebuild-embeddings", action="store_true", help="Rebuild BGE-M3 chunk embeddings from 0 into work/")
    args = ap.parse_args()
    asyncio.run(
        run_multidoc_version_async(
            version_dir=version_dir,
            version_id=version_id,
            variant=variant,
            chunk_method=chunk_method,
            mode=args.mode,
            remote_url=args.url,
            save_snapshot=args.save_snapshot,
            timing_sample=args.timing_sample,
            seed_caches=not args.no_seed_cache,
            rebuild_embeddings=args.rebuild_embeddings,
        )
    )


def _searched_docs(items: Sequence[Any], ws: Sequence[str]) -> List[str]:
    """The documents a question's searches look in (an item naming none searches the whole selection)."""
    return list(dict.fromkeys(d for it in items for d in (it.document_ids or ws)))


def _pack_row(q: Dict[str, Any], routing: str, plan_len: int, chosen: List[str], cl100k: int, work: Dict[str, Any], ev: Dict[str, Any],
              docs: Sequence[str] = ()) -> Dict[str, Any]:
    row = {
        "id": q["financebench_id"],
        "split": q["provenance"]["split"],
        "structure": q.get("structure") or "unknown",
        "behavior": q.get("behavior") or "unknown",
        "routing": routing,
        "plan_len": plan_len,
        "chunks": chosen,
        "n_chunks": len(chosen),
        "ctx_tokens_cl100k": cl100k,
        "asked_pairs": work["asked_pairs"],
        "asked_tokens": work["asked_tokens"],
        "docs_searched": list(docs),
        "docs_required": [nd(d) for d in q.get("required_docs") or []],
        **ev,
    }
    return row


def _print_multidoc_summary(version_id: str, mode: str, m: Dict[str, Any]) -> None:
    print(f"[{version_id} | {mode}] Gold v2 (187 scored: 129 dev / 58 test):", flush=True)
    if "variants" in m:
        for k, s in m["variants"].items():
            a, d, t, b = s["all"], s["dev"], s["test"], s["budget"]
            print(
                f"  {k:16s}: page_compl All={a['page_compl_pct']:5.2f}% ({a['page_compl_cnt']}) | "
                f"Dev={d['page_compl_pct']:5.2f}% | Test={t['page_compl_pct']:5.2f}% | "
                f"strict={a['strict_compl_pct']:5.2f}% | ctxSlot={a['ctx_slot_pct']:5.2f}% | "
                f"chunks={b['mean_chunks']} cl100k={b['mean_ctx_cl100k']} pairs={b['asked_pairs_mean']}",
                flush=True,
            )
    else:
        s = m["summary"]
        a, d, t, b = s["all"], s["dev"], s["test"], s["budget"]
        print(
            f"  page_compl All={a['page_compl_pct']:5.2f}% ({a['page_compl_cnt']}) | "
            f"Dev={d['page_compl_pct']:5.2f}% ({d['page_compl_cnt']}) | Test={t['page_compl_pct']:5.2f}% ({t['page_compl_cnt']}) | "
            f"strict={a['strict_compl_pct']:5.2f}% | ctxDoc={a['ctx_doc_pct']:5.2f}% ctxSlot={a['ctx_slot_pct']:5.2f}% | "
            f"chunks={b['mean_chunks']} cl100k={b['mean_ctx_cl100k']} pairs={b['asked_pairs_mean']}",
            flush=True,
        )
