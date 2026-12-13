"""Compact self-check for versions/_shared/ metrics, stats, and dataset integrity."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _shared.datasets import load_catalog_v2, load_fb150, load_gold_v2
from _shared.metrics import GoldV2Store, eval_fb150_rankings, eval_gold_v2_question, summarize_gold_v2
from _shared.stats import exact_sign_test, paired_bootstrap_ci


def test_canonical_datasets() -> None:
    fb = load_fb150()
    gv2 = load_gold_v2()
    cat = load_catalog_v2()
    assert len(fb) == 150
    assert len(gv2) == 200
    assert len(cat) == 50


def test_paper_vs_strict_boundary_clipping() -> None:
    # Chunk 0 crosses pages 5 (10% tokens) and 6 (90% tokens) -> std hit for page 5, NOT strict hit (>=30%)
    # Chunk 1 is pure page 5 (100% tokens) -> both std and strict hit
    # Chunk 2 is pure page 7 (100% tokens) -> second evidence page for multi-page compl@6 check
    chunks = [
        {"doc_id": "ACME_2022_10K", "chunk_id": "c0", "text": "revenue was 1250 million", "token_count": 200, "page_tok": {"5": 20, "6": 180}, "source_pages": [5, 6], "page_num": 5},
        {"doc_id": "ACME_2022_10K", "chunk_id": "c1", "text": "operating income 340 million", "token_count": 200, "page_tok": {"5": 200}, "source_pages": [5], "page_num": 5},
        {"doc_id": "ACME_2022_10K", "chunk_id": "c2", "text": "total assets 5000 million", "token_count": 200, "page_tok": {"7": 200}, "source_pages": [7], "page_num": 7},
    ]
    gold = [
        {
            "financebench_id": "q1",
            "doc_name": "ACME_2022_10K",
            "company": "ACME",
            "question": "What was revenue?",
            "question_type": "metrics-generated",
            "evidence": [
                {"evidence_page_num": 4, "evidence_text": "revenue was 1250 million"},  # 0-idx 4 -> page 5
                {"evidence_page_num": 6, "evidence_text": "total assets 5000 million"},  # 0-idx 6 -> page 7
            ],
        }
    ]
    # Ranking [0] only hits page 5 via boundary clip -> std R@1=100%, strict R@1=0%, boundary_clipped=1
    s1, r1 = eval_fb150_rankings([[0]], chunks, gold, primary_k=6)
    assert s1["paper_metric"]["std_R@1"] == 100.0
    assert s1["strict_metric"]["strict_R@1"] == 0.0
    assert s1["paper_vs_strict_diagnostics"]["boundary_clipped_hits_k6"] == 1
    assert r1[0]["compl6"] is False

    # Ranking [1] hits page 5 strictly, misses page 7 -> strict R@6=100%, compl@6=0%, partial_multipage=1
    s2, _ = eval_fb150_rankings([[1]], chunks, gold, primary_k=6)
    assert s2["strict_metric"]["strict_R@6"] == 100.0
    assert s2["strict_metric"]["compl@6"] == 0.0
    assert s2["paper_vs_strict_diagnostics"]["partial_multipage_hits_k6"] == 1

    # Ranking [1, 2] hits both page 5 and 7 strictly -> compl@6=100%
    s3, _ = eval_fb150_rankings([[1, 2]], chunks, gold, primary_k=6)
    assert s3["strict_metric"]["compl@6"] == 100.0
    assert s3["strict_metric"]["compl@6_multi"] == 100.0


def test_fb150_page_text_rule_needs_the_evidence_words() -> None:
    """compl@6_page_text (same rule as Gold v2 'page'): an evidence item counts only when a top-6 chunk of the right filing has text from its page AND
    holds >= 50 % of the item's distinctive words; an item with < 6 distinctive words needs the page only. The 30 % rule (compl@6) stays as it is."""
    ev_long = "Net revenue was 1250 million dollars in fiscal 2022, driven by growth"  # 8 distinctive words
    chunks = [
        {"doc_id": "ACME_2022_10K", "chunk_id": "wrong_half", "text": "operating income 340 million", "token_count": 200, "page_tok": {"5": 200}, "source_pages": [5], "page_num": 5},
        {"doc_id": "ACME_2022_10K", "chunk_id": "right_half", "text": "net revenue was 1250 million dollars in fiscal 2022 driven by growth", "token_count": 200, "page_tok": {"5": 200}, "source_pages": [5], "page_num": 5},
        {"doc_id": "OTHER_2022_10K", "chunk_id": "other_doc", "text": ev_long, "token_count": 200, "page_tok": {"5": 200}, "source_pages": [5], "page_num": 5},
        {"doc_id": "ACME_2022_10K", "chunk_id": "page7", "text": "anything at all", "token_count": 200, "page_tok": {"7": 200}, "source_pages": [7], "page_num": 7},
    ]
    gold = [{"financebench_id": "q1", "doc_name": "ACME_2022_10K", "company": "ACME", "question": "Revenue?", "question_type": "metrics-generated",
             "evidence": [{"evidence_page_num": 4, "evidence_text": ev_long}]}]
    s, r = eval_fb150_rankings([[0]], chunks, gold, primary_k=6)
    assert r[0]["compl6"] is True and r[0]["compl6_page_text"] is False  # right page, wrong half of it
    assert s["strict_metric"]["compl@6"] == 100.0 and s["strict_metric"]["compl@6_page_text"] == 0.0
    _, r = eval_fb150_rankings([[1]], chunks, gold, primary_k=6)
    assert r[0]["compl6_page_text"] is True
    _, r = eval_fb150_rankings([[2]], chunks, gold, primary_k=6)
    assert r[0]["compl6_page_text"] is False  # the words are there, but in another filing
    short = [dict(gold[0], evidence=[{"evidence_page_num": 6, "evidence_text": "Item 7"}])]  # < 6 distinctive words: page only
    _, r = eval_fb150_rankings([[3]], chunks, short, primary_k=6)
    assert r[0]["compl6_page_text"] is True
    two = [dict(gold[0], evidence=[{"evidence_page_num": 4, "evidence_text": ev_long}, {"evidence_page_num": 6, "evidence_text": "Item 7"}])]
    _, r = eval_fb150_rankings([[1, 3]], chunks, two, primary_k=6)
    assert r[0]["compl6_page_text"] is True
    _, r = eval_fb150_rankings([[0, 3]], chunks, two, primary_k=6)
    assert r[0]["compl6_page_text"] is False


def test_single_doc_ladder_equals_production_retrieve_research() -> None:
    """The single-doc ladder re-implements the search in versions/01_single_doc/_single_common.py. Production's single-filing path is
    HybridSearchService.retrieve_research (dense RRF of [question x2, 3 sub-queries x1] -> pool 20 -> Qwen3 fusion -> top 6). Run that production method on
    in-memory stand-ins fed with the SAME cached inputs (st1024_chandra chunks + vectors, query vectors, sub-queries, Qwen scores) and require the same
    6 chunks in the same order as v3_chandra_final R3f for all 150 questions."""
    import asyncio
    import json
    import os
    import pickle

    import numpy as np

    from _shared.datasets import BACKEND_DIR, EMB_AUDIT_DIR, EXP_DIR, SNAPSHOTS_DIR, load_audit_chunks, load_fb150, nd
    from _shared.gpu_client import QwenScoreStore, load_or_rebuild_audit_dense

    prev = os.getcwd()
    os.chdir(BACKEND_DIR)
    try:
        sys.path.insert(0, str(BACKEND_DIR))
        from app.core.config import settings
        from app.modules.retrieval import hybrid_search as HS
    finally:
        os.chdir(prev)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "02_multi_doc"))
    from _multi_common import InMemoryChunkRepo, _make_hybrid_service

    gold = load_fb150()
    chunks = load_audit_chunks("st1024_chandra", "eval_84")
    dense, _ = load_or_rebuild_audit_dense(EMB_AUDIT_DIR / "st1024_chandra" / "eval_84", chunks)
    by_doc = {}
    for i, c in enumerate(chunks):
        by_doc.setdefault(nd(c["doc_id"]), []).append(i)
    by_doc = {d: np.asarray(v, dtype=np.int32) for d, v in by_doc.items()}

    payload = pickle.loads((SNAPSHOTS_DIR / "query_vectors_fb150.pkl").read_bytes())
    vec = {}
    for qi, g in enumerate(gold):
        vec[g["question"]] = payload["dense"][qi]
        sub = payload["sub"][g["financebench_id"]]
        for t, v in zip(sub["texts"], sub["dense"]):
            vec.setdefault(t, v)

    class Embedder:
        async def embed_queries(self, texts):
            return [np.asarray(vec[t], dtype=np.float32) for t in texts]

    class OneDocIndex:  # QdrantRetriever.search_vectors with a document filter: cosine over that filing's chunks, best first
        async def search_vectors(self, vectors, notebook_id, document_id=None, limit=5, per_vector_documents=None):
            idx = by_doc[document_id]
            out = []
            for v in vectors:
                s = dense[idx] @ np.asarray(v, dtype=np.float32)
                top = np.argsort(-s, kind="stable")[:limit]
                out.append([{"chunk_id": chunks[int(idx[i])]["chunk_id"], "score": float(s[i])} for i in top])
            return out

    store = QwenScoreStore(SNAPSHOTS_DIR / "qwen_scores_fb150.jsonl", mode="probe",
                           seed_paths=(EXP_DIR / "outputs" / "retrieval_audit" / "cache" / "fb150_qwen_scores.jsonl",))

    class Reranker:  # QwenRerankerService.score(query, texts) from the cache
        async def score(self, query, texts):
            store.ensure_pairs([(query, t) for t in texts])
            return [store.get(query, t) for t in texts]

    svc = _make_hybrid_service(HS, OneDocIndex(), InMemoryChunkRepo(chunks, by_doc), Embedder(), Reranker())
    assert settings.RERANK_ENABLED and settings.SUBQUERY_COUNT == 3 and settings.FIRST_STAGE_LIMIT == 200
    assert settings.RETRIEVAL_POOL_SIZE == 20 and settings.RETRIEVAL_TOP_K == 6

    ladder = {json.loads(l)["id"]: json.loads(l)["top_chunk_ids"][:6]
              for l in open(Path(__file__).resolve().parents[1] / "01_single_doc/v3_chandra_final/results/per_question_R3f.jsonl", encoding="utf-8")}

    async def run():
        out = {}
        for g in gold:
            svc._qwen = {}
            subs = payload["sub"][g["financebench_id"]]["texts"]
            got = await svc.retrieve_research(g["question"], list(subs), "nb", nd(g["doc_name"]))
            out[g["financebench_id"]] = [c["chunk_id"] for c in got]
        return out

    prod = asyncio.run(run())
    assert not store.missing, f"{len(store.missing)} reranker pairs production asks for are not in the cache"
    diff = [qid for qid in ladder if prod[qid] != ladder[qid]]
    same_set = [qid for qid in diff if set(prod[qid]) == set(ladder[qid])]
    assert not diff, (f"{len(diff)}/150 questions differ ({len(same_set)} same 6 chunks in another order): "
                      + "; ".join(f"{q} production {prod[q]} ladder {ladder[q]}" for q in diff[:3]))


def test_gold_v2_and_stats() -> None:
    chunks = [
        {"doc_id": "ALPHA_2022_10K", "chunk_id": "a1", "text": "Consolidated revenues were 9,850 million in fiscal 2022.", "token_count": 100, "page_tok": {"10": 100}, "source_pages": [10], "page_num": 10},
        {"doc_id": "BETA_2022_10K", "chunk_id": "b1", "text": "Net sales reached 4,200 million in fiscal 2022.", "token_count": 100, "page_tok": {"12": 100}, "source_pages": [12], "page_num": 12},
    ]
    store = GoldV2Store(chunks)
    q = {
        "financebench_id": "g1",
        "provenance": {"split": "test"},
        "structure": "cross_company",
        "required_docs": ["ALPHA_2022_10K", "BETA_2022_10K"],
        "workspace": ["ALPHA_2022_10K", "BETA_2022_10K"],
        "evidence": [
            {"doc_name": "ALPHA_2022_10K", "evidence_page_num": 9, "evidence_text": "Consolidated revenues were 9,850 million", "is_primary": True},
            {"doc_name": "BETA_2022_10K", "evidence_page_num": 11, "evidence_text": "Net sales reached 4,200 million", "is_primary": True},
        ],
        "slots": [{"slot": "s1", "raw_string": "9,850", "entity": "ALPHA"}, {"slot": "s2", "raw_string": "4,200", "entity": "BETA"}],
    }
    res = eval_gold_v2_question(q, store, ["a1"], [{"pre": ["a1", "b1"], "head": ["a1", "b1"]}])
    assert res["page"]["R"] is True and res["page"]["comp"] is False
    assert [it["stage"] for it in res["page"]["items"]] == ["chosen", "cut_by_selection"]

    res_full = eval_gold_v2_question(q, store, ["a1", "b1"], [{"pre": ["a1", "b1"], "head": ["a1", "b1"]}])
    assert res_full["page"]["comp"] is True and res_full["strict"]["comp"] is True
    summ = summarize_gold_v2([{**res_full, "id": "g1", "split": "test", "structure": "cross_company", "n_chunks": 2, "ctx_tokens_cl100k": 250}])
    assert summ["test"]["page_compl_pct"] == 100.0

    # Deterministic bootstrap + exact sign test
    d1 = paired_bootstrap_ci([1, 1, 1, 1, 1, 1, 1, 1], [0, 0, 0, 0, 0, 0, 1, 1], n_boot=2000, seed=42)
    d2 = paired_bootstrap_ci([1, 1, 1, 1, 1, 1, 1, 1], [0, 0, 0, 0, 0, 0, 1, 1], n_boot=2000, seed=42)
    assert d1 == d2 and d1[0] == 75.0
    fix, brk, p = exact_sign_test([1, 1, 1, 1, 1, 1, 1, 1], [0, 0, 0, 0, 0, 0, 1, 1])
    assert (fix, brk) == (6, 0) and p < 0.05


def own_scripts(versions_dir: Path) -> list:
    """The project's own scripts: _data holds downloaded datasets (git-ignored), whose example code is not ours to compile."""
    return sorted(p for p in versions_dir.rglob("*.py") if p.relative_to(versions_dir).parts[0] != "_data")


def test_own_scripts_skip_the_downloaded_data_folder(tmp_path) -> None:
    for rel in ("01_single_doc/run.py", "_data/external/set/examples/evaluate.py"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x = 1\n", encoding="utf-8")
    assert [p.relative_to(tmp_path).as_posix() for p in own_scripts(tmp_path)] == ["01_single_doc/run.py"]


def test_compile_and_runners_smoke() -> None:
    import asyncio
    import os
    import py_compile
    import tempfile
    import numpy as np

    versions_dir = Path(__file__).resolve().parents[1]
    py_files = own_scripts(versions_dir)
    assert len(py_files) >= 20, f"Expected >=20 scripts in versions/, got {len(py_files)}"
    for pf in py_files:
        py_compile.compile(str(pf), doraise=True)

    # 1) Single-doc common smoke check (pure Python + numpy, 0 GPU, 0 API)
    sys.path.insert(0, str(versions_dir / "01_single_doc"))
    from _single_common import dense_retrieve_orders, recursive_char_split, rerank_fb150_stage, rrf_orders_weighted
    from _shared.gpu_client import QwenScoreStore, sha1

    pieces = recursive_char_split(("Revenue grew steadily across all segments. " * 40).strip(), chunk_size=200, chunk_overlap=30)
    assert len(pieces) >= 4 and all(len(p) <= 200 for p in pieces)

    chunks = [
        {"doc_id": "D1", "chunk_id": "d1_0", "text": "alpha revenue 100", "token_count": 50, "page_tok": {"1": 50}, "source_pages": [1], "page_num": 1, "has_tbl": False},
        {"doc_id": "D1", "chunk_id": "d1_1", "text": "beta operating income 250", "token_count": 700, "page_tok": {"2": 700}, "source_pages": [2], "page_num": 2, "has_tbl": False},
        {"doc_id": "D2", "chunk_id": "d2_0", "text": "gamma net sales 400", "token_count": 60, "page_tok": {"1": 60}, "source_pages": [1], "page_num": 1, "has_tbl": True},
    ]
    mat = np.asarray([[1.0, 0.0], [0.2, 0.98], [0.0, 1.0]], dtype=np.float32)
    mat /= np.linalg.norm(mat, axis=1, keepdims=True)
    q_mat = np.asarray([[0.9, 0.4]], dtype=np.float32)
    q_mat /= np.linalg.norm(q_mat, axis=1, keepdims=True)
    gold = [{"financebench_id": "q1", "doc_name": "D1", "question": "What is beta income?"}]

    r0 = dense_retrieve_orders(mat, chunks, q_mat, gold, store="single", top_n=10)
    assert list(r0[0]) == [0, 1]
    sub_map = {"q1": {"texts": ["beta income"], "dense": np.asarray([[0.0, 1.0]], dtype=np.float32)}}
    r2 = rrf_orders_weighted(mat, chunks, q_mat, sub_map, gold, store="single", top_n=10)
    assert set(r2[0]) == {0, 1}

    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "qw.jsonl"
        store = QwenScoreStore(sp, mode="replay")
        store.scores[(sha1("What is beta income?"), sha1("alpha revenue 100"))] = 0.1
        store.scores[(sha1("What is beta income?"), sha1("beta operating income 250"))] = 0.95
        pure, fused, st, pairs = rerank_fb150_stage(r0, chunks, gold, store, pool=2)
        assert int(pure[0][0]) == 1 and len(pairs) == 2 and st["rerank_pairs_per_q"] == 2.0

    # 2) Multi-doc common + production HybridSearchService smoke check (0 GPU, 0 API, 0 Mongo/Qdrant)
    sys.path.insert(0, str(versions_dir / "02_multi_doc"))
    from _shared.datasets import BACKEND_DIR
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    from _multi_common import InMemoryChunkRepo, InMemoryIndex, SnapshotReranker, _make_hybrid_service, r5_repair_plan

    prev_cwd = os.getcwd()
    os.chdir(BACKEND_DIR)
    try:
        from app.modules.query_router.planner import PlanItem
        from app.modules.retrieval import hybrid_search as HS
        from app.modules.retrieval.fusion import fuse_with_rerank
        from app.modules.retrieval.term_cache import TERMS

        assert fuse_with_rerank(["a", "b"], [0.1, 0.9])[0] in ("a", "b")
        rep = r5_repair_plan([("rev", ["d1"])], ["d1", "d2"], "compare rev", ["d1", "d2"])
        assert any(ds == ["d2"] for _, ds in rep)

        by_doc = {"d1": np.asarray([0, 1], dtype=np.int32), "d2": np.asarray([2], dtype=np.int32)}
        idx = InMemoryIndex(mat, chunks, by_doc)
        repo = InMemoryChunkRepo(chunks, by_doc)

        class _FakeEmbedder:
            async def embed_queries(self, texts):
                return [[0.7, 0.7] for _ in texts]

        class _FakeReranker:
            async def score_pairs(self, pairs):
                return [0.9 if "beta" in p or "gamma" in p else 0.2 for _, p in pairs]

        TERMS.clear()
        HS.SEARCH_PARTS.set({})
        HS.SEARCH_COUNTS.set({})
        svc = _make_hybrid_service(HS, idx, repo, _FakeEmbedder(), _FakeReranker())
        out = asyncio.run(svc.retrieve_planned("compare beta and gamma", [PlanItem("beta income", ["d1"]), PlanItem("gamma sales", ["d2"])], "nb", ["d1", "d2"]))
        got_ids = {c["chunk_id"] for c in out}
        assert "d1_1" in got_ids and "d2_0" in got_ids, f"Unexpected retrieve_planned output: {got_ids}"
    finally:
        os.chdir(prev_cwd)

    # 3) Stratified sampler determinism check
    from _shared.generate_llm_snapshots import stratified_sample_fb150, stratified_sample_gold_v2_test
    sys.path.insert(0, str(versions_dir / "03_probabilistic_audit"))
    from spotcheck_sample import draw_fb150_sample, draw_gold_v2_test_sample

    fb, gv2 = load_fb150(), load_gold_v2()
    assert len(stratified_sample_fb150(fb, 30)) == 30
    assert len(stratified_sample_gold_v2_test(gv2, 30)) == 30
    assert len(draw_fb150_sample(fb, 15)) == 15
    assert len(draw_gold_v2_test_sample(gv2, 15)) == 15


    # 4) st1024 Chunker Parity Check vs backend/app/modules/ingestion/chunker.py (Plan Row #3 & Pha 1)
    from tokenizers import Tokenizer
    from _shared.datasets import CHUNKS_AUDIT_DIR, DOCLING_PP_50, DOCLING_PP_84

    tok = Tokenizer.from_file(str(BACKEND_DIR / "storage" / "models" / "bge-m3-fp16" / "tokenizer.json"))
    prev_cwd2 = os.getcwd()
    os.chdir(BACKEND_DIR)
    try:
        from app.modules.ingestion.chunker import FinancialChunkerService
    finally:
        os.chdir(prev_cwd2)

    import json
    import re

    for corpus, pp_dir, sample_docs in [
        ("eval_84", DOCLING_PP_84, ["3M_2018_10K", "ACTIVISIONBLIZZARD_2019_10K", "ADOBE_2015_10K"]),
        ("heldout_50", DOCLING_PP_50, sorted(d.name for d in DOCLING_PP_50.iterdir() if d.is_dir())[:3]),
    ]:
        stored_by_doc = {}
        with open(CHUNKS_AUDIT_DIR / "st1024" / f"chunks_{corpus}.jsonl", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    d = r.get("doc") or r.get("doc_id")
                    if d in sample_docs:
                        stored_by_doc.setdefault(d, []).append(r)
        for doc_id in sample_docs:
            cache_tok = {}
            ntok = lambda s: 0 if not s else cache_tok.setdefault(s, len(tok.encode(s, add_special_tokens=False).ids))
            pages = []
            for pf in sorted((pp_dir / doc_id / "pages").glob("page_*.md")):
                raw = pf.read_text(encoding="utf-8").replace("<!-- image -->", "")
                md = re.sub(r"\n{3,}", "\n\n", raw).strip()
                if md:
                    pages.append({"page_number": int(pf.stem[5:]), "text": md})
            gen = FinancialChunkerService.chunk_document("nb", doc_id, pages, count_tokens=ntok, size=1024)
            ref = stored_by_doc[doc_id]
            assert len(gen) == len(ref), f"{doc_id}: len {len(gen)} != {len(ref)}"
            for g, s in zip(gen, ref):
                assert g.chunk_id == s["chunk_id"], f"{doc_id}: id {g.chunk_id} != {s['chunk_id']}"
                assert g.token_count == s["tokens"], f"{doc_id}: tok {g.token_count} != {s['tokens']}"
                assert g.content == s["text"], f"{doc_id}: content mismatch on {g.chunk_id}"


def test_probe_mode_counts_missing_pairs_without_gpu() -> None:
    """mode="probe": seeds are read like live, a missing pair is counted (and scored 0.0 for the run) instead of raising; nothing is written."""
    import tempfile
    from _shared.gpu_client import QwenScoreStore, sha1

    with tempfile.TemporaryDirectory() as td:
        snap, seed = Path(td) / "snap.jsonl", Path(td) / "seed.jsonl"
        seed.write_text('{"q": "%s", "h": "%s", "s": 0.7}\n' % (sha1("q"), sha1("known")), encoding="utf-8")
        store = QwenScoreStore(snap, mode="probe", seed_paths=(seed,))
        store.ensure_pairs([("q", "known"), ("q", "new1"), ("q", "new1"), ("q", "new2")])
        assert store.get("q", "known") == 0.7 and store.get("q", "new1") == 0.0
        assert store.missing == {(sha1("q"), sha1("new1")), (sha1("q"), sha1("new2"))}
        assert not snap.exists()


def test_doc_routing_summary() -> None:
    """Document level over the scored questions: full = every required document searched, exact = exactly them, extra = searched not required."""
    from _shared.metrics import doc_routing

    def row(i, split, searched, required):
        return {"id": i, "split": split, "page": {}, "docs_searched": searched, "docs_required": required}

    rows = [row("a", "dev", ["d1", "d2"], ["d1", "d2"]), row("b", "dev", ["d1", "d2", "d3"], ["d1"]), row("c", "test", ["d1"], ["d1", "d2"]),
            {"id": "z", "split": "dev", "docs_searched": [], "docs_required": []}]  # behaviour question: not scored
    got = doc_routing(rows)
    assert got["all"] == {"n": 3, "full_pct": 66.67, "exact_pct": 33.33, "docs_mean": 2.0, "extra_docs_mean": 0.67, "missing_cnt": 1}
    assert got["test"]["full_pct"] == 0.0 and got["dev"]["n"] == 2


def test_r5_cards_are_the_production_cards() -> None:
    """R5 must read the card production builds (scope.catalog_card from the document metadata: period, fiscal year, years covered), not the raw
    catalog `card` (no year): with the raw card R5 named every filing of a company and the ladder searched extra documents (exact 78.6 vs 96.3 %)."""
    import os
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "02_multi_doc"))
    from _shared.datasets import BACKEND_DIR, nd
    from _multi_common import production_cards

    prev = os.getcwd()
    os.chdir(BACKEND_DIR)
    try:
        from app.modules.query_router.catalog_route import r5
        cards = production_cards(load_catalog_v2())
        acti = sorted(d for d in cards if d.startswith("activisionblizzard_"))
        assert len(acti) >= 2 and cards[acti[0]]["fiscal_year"] and cards[acti[0]]["period"].startswith("FY")
        year = cards[acti[0]]["fiscal_year"]
        assert r5(f"What was Activision Blizzard's revenue in {year}?", acti, cards) == [acti[0]]
    finally:
        os.chdir(prev)


def test_run_log_writes_header_cache_questions_and_summary() -> None:
    """runlog.RunLog: one run.log per run with the config, the inputs (size, sha256, lines), the cache use, one line per question, the summary."""
    import logging
    import tempfile
    from _shared.gpu_client import QwenScoreStore, sha1
    from _shared.runlog import RunLog, diff_paths, fmt_multi_row

    with tempfile.TemporaryDirectory() as td:
        inp = Path(td) / "plans.jsonl"
        inp.write_text('{"a": 1}\n{"a": 2}\n', encoding="utf-8")
        store = QwenScoreStore(Path(td) / "none.jsonl", mode="probe")
        store.scores[(sha1("q"), sha1("known"))] = 0.5
        store.ensure_pairs([("q", "known"), ("q", "new")])
        assert (store.hits, len(store.missing)) == (1, 1)

        row = {"id": "mdg_1", "split": "dev", "structure": "cross_year", "routing": "planner", "plan_len": 2, "n_chunks": 9,
               "ctx_tokens_cl100k": 7000, "asked_pairs": 80, "docs_searched": ["a", "b", "c"], "docs_required": ["a", "b"],
               "page": {"comp": False, "items": [{"doc": "a", "page": 5, "covered": True, "stage": "chosen"},
                                                 {"doc": "b", "page": 7, "covered": False, "stage": "cut_by_selection"}]},
               "strict": {"comp": False}, "context_cov": {"slot_anypage_compl": True}}
        line = fmt_multi_row(row)
        assert "mdg_1" in line and "FAIL" in line and "b p7 (cut_by_selection)" in line and "extra=[c]" in line

        log_path = Path(td) / "run.log"
        with RunLog(log_path, "v_test", "replay") as log:
            log.config({"rel": 0.2})
            log.inputs({"plans": inp, "chunk_method": "st1024"})
            log.cache("rerank pairs", store)
            log.question(line)
            logging.getLogger("datn_finance").info("Planned search, 3 searches")  # backend lines go to the file
            log.summary({"page_compl": "1/1"})
        text = log_path.read_text(encoding="utf-8")
        for needle in ("v_test", "replay", "rel = 0.2", "plans.jsonl", "2 lines", "rerank pairs", "from cache 1", "missing 1",
                       "mdg_1", "Planned search", "page_compl = 1/1", "elapsed"):
            assert needle in text, needle

    assert diff_paths({"a": {"b": 1, "c": 2}, "d": [1]}, {"a": {"b": 1, "c": 3}, "d": [1], "e": 0}) == ["a.c: 2 -> 3"]


def test_cut_reasons_follow_the_production_allocation() -> None:
    """score_trace.classify: every chunk of every search gets the first rule that drops it, in production order (allocate_planned):
    below the reranker head -> rel x best Qwen -> question lane keeps 3 -> round robin chunk ceiling -> token budget -> chosen."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "02_multi_doc"))
    from score_trace import classify

    lanes = [
        (["a1", "a2", "a3", "a9"], {"a1": 0.9, "a2": 0.5, "a3": 0.1}),          # a9 beyond the head; a3 < 0.2 x 0.9
        (["b1", "b2", "b3"], {"b1": 0.8, "b2": 0.7, "b3": 0.6}),
        (["q1", "q2", "q3", "q4", "q5"], {"q1": 0.9, "q2": 0.9, "q3": 0.9, "q4": 0.9, "q5": 0.9}),  # question lane: keeps 3
    ]
    tokens = {c: 100 for c in ["a1", "a2", "a3", "a9", "b1", "b2", "b3", "q1", "q2", "q3", "q4", "q5"]}
    tokens["b2"] = 1000  # b2 does not fit the budget
    got = classify(lanes, tokens, max_chunks=6, max_tokens=600, rel=0.2, keep=3)
    # round robin over kept [a1 a2] [b1 b2 b3] [q1 q2 q3] -> a1 b1 q1 a2 b2 q2 (ceiling 6: b3, q3 out) -> token cap stops at b2
    assert got["chosen"] == ["a1", "b1", "q1", "a2"]
    s = got["status"]
    assert (s["a9"], s["a3"], s["q4"], s["b3"], s["q3"], s["b2"], s["q2"], s["a1"]) == (
        "below_rerank_head", "cut_rel", "cut_question_keep", "cut_chunk_cap", "cut_chunk_cap", "cut_token_budget", "cut_token_budget", "chosen")
    assert got["lanes"][0][0] == {"chunk": "a1", "qwen": 0.9, "rel": 1.0, "status": "chosen"}


if __name__ == "__main__":
    test_cut_reasons_follow_the_production_allocation()
    test_run_log_writes_header_cache_questions_and_summary()
    test_r5_cards_are_the_production_cards()
    test_doc_routing_summary()
    test_probe_mode_counts_missing_pairs_without_gpu()
    test_canonical_datasets()
    test_paper_vs_strict_boundary_clipping()
    test_gold_v2_and_stats()
    test_compile_and_runners_smoke()
    print("ALL _shared + runner smoke + st1024 parity self-checks PASSED")
