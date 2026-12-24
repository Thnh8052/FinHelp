"""Planner against shared search at the same context size, on the production retrieval code (RULE.md).
Every cell goes through HybridSearchService.retrieve_planned; only the searches (query, reports) and the settings differ."""
import asyncio
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_lab"))
_WORD = re.compile(r"[a-z0-9$%.\-]+")


# ---- searches of each arm
def lanes(arm, queries, question, plan, scope):
    """[(query, [reports])]: `queries` "Q" the question, "S" the planner's sub-queries, "QS" both (sub-queries first, as production)."""
    plan = [(p["query"], list(p["docs"] or scope)) for p in plan]
    chosen = list(dict.fromkeys(d for _, ds in plan for d in ds))
    if arm == "pool":
        subs = list(dict.fromkeys(q for q, _ in plan if q != question))
        return [(q, list(scope)) for q in (subs if "S" in queries else []) + ([question] if "Q" in queries else [])]
    if arm == "each":
        plan, chosen = [(q, list(scope)) for q in dict.fromkeys(q for q, _ in plan if q != question)], list(scope)
    out = [(q, [d]) for q, ds in plan for d in ds] if "S" in queries else []
    if "Q" in queries:
        out += [(question, [d]) for d in chosen if (question, [d]) not in out]
    return out


def depth(top, n_plan, n_arm):
    """Candidates reranked per search, so a shared-search question gets as many as the same question with the planner (never fewer than `top`)."""
    return max(top, math.ceil(top * n_plan / max(1, n_arm)))


# ---- second scorer, written from appendix B of the thesis only
def _words(text):
    found = (w.strip(".-") for w in _WORD.findall(text.lower().replace(",", " ").replace("|", " ")))
    raw = (w for w in found if len(w) >= 2)
    return {w for w in raw if len(w) >= 5 or any(ch.isdigit() for ch in w)}


def _matches(item, chunk):
    norm = lambda d: str(d).lower().replace("-", "_").strip()  # noqa: E731
    if norm(item["doc_name"]) != norm(chunk["doc_id"]) or str(int(item["evidence_page_num"]) + 1) not in chunk["page_tok"]:
        return False
    need = _words(item.get("evidence_text") or "")
    return len(need) < 6 or 2 * len(need & _words(chunk["text"])) >= len(need)


def complete(evidence, chunks):
    items = [e for e in evidence if "evidence_page_num" in e]
    main = [e for e in items if e.get("is_primary", True)] or items
    return all(any(_matches(e, c) for c in chunks) for e in main)


def share(evidence, chunks):
    items = [e for e in evidence if "evidence_page_num" in e]
    return sum(any(_matches(e, c) for e in items) for c in chunks) / len(chunks) if chunks else 0.0


# ---- settings of the cells
SIX = {"MULTIDOC_MIN_CHUNKS": 6, "MULTIDOC_CHUNKS_PER_FILE": 0, "MULTIDOC_PLANNED_MAX_TOKENS": 10**9}
CAP = {"MULTIDOC_MIN_CHUNKS": 60, "MULTIDOC_CHUNKS_PER_FILE": 4, "MULTIDOC_PLANNED_MAX_TOKENS": 13000}


class Bench:
    def __init__(self, store="st1024_chandra", mode="live"):
        import lab
        import parts
        self.lab, self.M, self.parts = lab, lab.M, parts
        M = lab.M
        M.os.chdir(M.BACKEND_DIR)
        from app.core.config import settings
        from app.modules.query_router.planner import PlanItem
        from app.modules.retrieval import hybrid_search as HS
        from app.modules.retrieval.term_cache import TERMS
        TERMS.max_chunks = 10**6  # production keeps 8,000 chunks (a notebook has at most 5 reports); with the 50 reports at once the evicted ones would count 0 token
        self.settings, self.HS, self.TERMS, self.PlanItem = settings, HS, TERMS, PlanItem
        self.gold = [q for q in lab.gold() if q.get("required_docs")]
        self.chunks = M.load_audit_chunks(store, "heldout_50")
        dense, _ = M.load_or_rebuild_audit_dense(M.EMB_AUDIT_DIR / store / "heldout_50", self.chunks)
        by = {}
        for i, c in enumerate(self.chunks):
            by.setdefault(lab.nd(c["doc_id"]), []).append(i)
        self.by_doc = {d: M.np.asarray(v, dtype=M.np.int32) for d, v in by.items()}
        self.index = M.InMemoryIndex(dense, self.chunks, self.by_doc)
        self.repo = M.InMemoryChunkRepo(self.chunks, self.by_doc)
        client = M.RemoteGPUClient("") if mode == "live" else None
        snap = M.SNAPSHOTS_DIR
        old = M.EXP_DIR / "outputs" / "retrieval_audit" / "cache"
        self.qvecs = M.QueryVectorStore(snap / "query_vectors_gold_v2.pkl", mode="live", client=client, seed_path=old / "gold_v2_query_vectors.pkl")
        self.scores = M.QwenScoreStore(snap / "qwen_scores_gold_v2.jsonl", mode=mode, client=client, seed_paths=(old / "gold_v2_qwen_scores.jsonl",), auto_flush=True)
        self.reranker = M.SnapshotReranker(self.scores)
        self.svc = M._make_hybrid_service(HS, self.index, self.repo, self.qvecs, self.reranker)
        self.store = M.GoldV2Store(self.chunks)
        self.real = parts.low  # plan with lower-case report names
        base = lab.base_plans()
        self.plans = {q["financebench_id"]: self._plan(q, parts.low(base[q["financebench_id"]])) for q in self.gold}
        import tiktoken
        self.enc = tiktoken.get_encoding("cl100k_base")

    def _plan(self, q, plan):
        """The plan production searches: the planner's, plus one question search for each named report it misses."""
        ws, i = self.parts.WS[q["financebench_id"]], q["financebench_id"]
        items = self.M.r5_repair_plan([(p["query"], p["docs"]) for p in plan], self.parts.NAMED[i], q["question"], ws)
        return [{"query": a, "docs": b} for a, b in items]

    def tokens(self, ids):
        return sum(len(self.enc.encode(self.repo.by_id[c]["text"], disallowed_special=())) + self.settings.EXCERPT_HEADER_TOKENS for c in ids)

    def run(self, tag, arm, queries, *, dense=0.7, rerank=True, windows=False, keep=0, budget=CAP, rel=0.2, same_depth=True, scope=None, plans=None, top=15, limit=None, extra=None, write=True):
        """One cell; rows {id: {...}} also written to results/<tag>.jsonl."""
        out = HERE / "results" / f"{tag}.jsonl"
        s, t0 = self.settings, time.time()
        rows = {}
        fixed = {**budget, "MULTIDOC_DENSE_WEIGHT": dense, "MULTIDOC_REL_THRESHOLD": rel, "MULTIDOC_QUESTION_KEEP": keep, "MULTIDOC_QUESTION_LANE_PER_DOC": False,
                 "MULTIDOC_TOKEN_UNIT": "cl100k", "RERANK_WINDOWS_ENABLED": windows, "MULTIDOC_CANDIDATE_LIMIT": 10**6, "MULTIDOC_SEARCH_GUARD": 10**6, "RERANK_DEADLINE_SECONDS": 36000.0, **(extra or {})}
        old = {k: getattr(s, k) for k in (*fixed, "MULTIDOC_RERANK_TOP_N", "RERANK_WINDOW_TOP_K", "MULTIDOC_PER_ITEM_LIMIT")}
        expand, real_rerank, seen = self.HS.expand_plan, self.svc._rerank_items, []

        async def capture(plan_it, rankings, scores, top_n, extra=()):
            for pre in rankings:
                seen.append((list(pre), list(pre[:top_n]) if rerank else list(pre)))  # without a reranker every candidate reaches the selection
            return await real_rerank(plan_it, rankings, scores, top_n, extra)
        self.HS.expand_plan = lambda plan, *_: list(plan)  # the searches are already written out one by one
        self.svc._rerank_items = capture
        self.TERMS.clear()
        for k, v in fixed.items():
            setattr(s, k, v)
        try:
            for q in self.gold:
                i = q["financebench_id"]
                ws, plan = (scope or self.parts.WS[i]), (plans or self.plans)[i]
                ls = lanes(arm, queries, q["question"], plan, ws)
                n_plan = len(lanes("plan", queries, q["question"], plan, ws))
                k = depth(top, n_plan, len(ls)) if same_depth and arm == "pool" else top
                s.MULTIDOC_RERANK_TOP_N = k if rerank else 0
                s.RERANK_WINDOW_TOP_K = math.ceil(10 * k / 15)
                s.MULTIDOC_PER_ITEM_LIMIT = limit or (20 if arm != "pool" else max(60, k))
                seen.clear()
                work = self.reranker.reset_work()
                self.HS.SEARCH_PARTS.set({})
                self.HS.SEARCH_COUNTS.set({})
                cap = fixed["MULTIDOC_PLANNED_MAX_TOKENS"]
                found = asyncio.run(self.svc.retrieve_planned(q["question"], [self.PlanItem(a, b) for a, b in ls], "nb", ws)) if ls else []
                assert not (self.HS.SEARCH_PARTS.get() or {}).get("rerank_skipped"), f"reranker skipped on {i}"
                ids = [c["chunk_id"] for c in found]
                sent = [self.repo.by_id[c] for c in ids]
                assert self.tokens(ids) <= cap, f"{tag} {i}: {self.tokens(ids)} tokens sent, the cap is {cap}"
                first = self.store.evaluate_items(self.M_items(q), [self.store.id_to_idx[c] for c in ids])["comp"]
                second = complete(q["evidence"], sent)
                assert first == second, f"the two scorers differ on {tag} {i}"
                rows[i] = {"id": i, "split": q["provenance"]["split"], "structure": q.get("structure"), "comp": first, "chunks": ids, "tokens": self.tokens(ids), "pairs": work["asked_pairs"],
                           "evidence_share": share(q["evidence"], sent), "stages": self.stages(q, ids, seen), "searches": len(ls), "docs": len({d for _, ds in ls for d in ds})}
        finally:
            self.HS.expand_plan = expand
            self.svc._rerank_items = real_rerank
            for k, v in old.items():
                setattr(s, k, v)
        if write:
            out.write_text("\n".join(json.dumps(r) for r in rows.values()), encoding="utf-8")
        print(line(tag, rows, time.time() - t0), flush=True)
        return rows

    def stages(self, q, ids, seen):
        """Where each evidence item is lost first (same four stages as versions/_shared/metrics.py)."""
        from _shared.metrics import loss_stage
        pool, head = {c for p, _ in seen for c in p}, {c for _, h in seen for c in h}
        out = []
        for e in q["evidence"]:
            if "evidence_page_num" in e:
                out.append(loss_stage({c["chunk_id"] for c in self.chunks if _matches(e, c)}, pool, head, set(ids)))
        return out

    def M_items(self, q):
        from _shared.metrics import gold_v2_evidence_items
        return gold_v2_evidence_items(q, "page")


def line(tag, rows, sec=0.0):
    n, c = len(rows), sum(r["comp"] for r in rows.values())
    m = lambda f: sum(r[f] for r in rows.values()) / n  # noqa: E731
    d, t = ([r["comp"] for r in rows.values() if r["split"] == s] for s in ("dev", "test"))
    return (f"{tag:30} {c:3}/{n} {100 * c / n:5.2f} %  dev {sum(d)}/{len(d)} test {sum(t)}/{len(t)}  chunks {sum(len(r['chunks']) for r in rows.values()) / n:5.2f}  tokens {m('tokens'):6.0f}"
            f"  evidence {100 * m('evidence_share'):4.1f} %  pairs {m('pairs'):5.1f}  {sec:.0f} s")


def load(tag):
    return {r["id"]: r for r in map(json.loads, (HERE / "results" / f"{tag}.jsonl").read_text(encoding="utf-8").splitlines())}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
