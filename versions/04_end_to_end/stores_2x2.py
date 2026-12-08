"""The parser x chunking table of the end-to-end plan (PLAN_E2E_2026-12-03.md section 2): three new chunk stores of eval_84 and the production
single-report search (R3f) run on each. Tests: test_stores_2x2.py.

                         sliding 1024/128 (BGE-M3 tokens)     structure st1024 (production chunker)
  PyMuPDF text           pymupdf_sliding                      pymupdf_structure
  production parser      production_parser_sliding            st1024_chandra (exists: v3_chandra_final = production)

Page text:
  pymupdf             the v0 baseline parse (01_single_doc/v0_paper_baselines/work/parsed_pymupdf; 1-based pages)
  production_parser   each page's st1024_chandra chunks joined with a blank line. The page text production's parser left (Docling + fixes + the
                      122 pages Chandra read again) is not stored in versions/; on pages Chandra did not touch the joined chunks equal the parsed
                      page (300 random pages: similarity 1.0, checked 04/12/2026), and the chunker has no chunk across two pages.
Chunking: sliding = 01_single_doc/_single_common.py build_sliding_bge_chunks (the L2/L3 code); structure = production
FinancialChunkerService.chunk_document, size 1024, BGE-M3 token count, pages cleaned as in the chunker test of _shared/test_shared.py.
Search: _single_common.rrf_orders_weighted + rerank_fb150_stage on the report's own chunks (question x2 + 3 sub-queries x1 RRF -> 20 -> Qwen3
fused -> 6), the path whose result equals production retrieve_research on 150/150 questions (_shared/test_shared.py).
Caches: sub-queries and question vectors of 01_single_doc (same questions); chunk vectors in work/emb/<store>/ (GPU, BGE-M3);
reranker scores in work/qwen_scores_2x2.jsonl (seeded from the FinanceBench caches).

Run:  backend/.venv/Scripts/python.exe versions/04_end_to_end/stores_2x2.py build                  (CPU only: write the three stores)
      backend/.venv/Scripts/python.exe versions/04_end_to_end/stores_2x2.py search --mode probe     (count what the GPU must still do)
      backend/.venv/Scripts/python.exe versions/04_end_to_end/stores_2x2.py search --mode live --url <tunnel>
      backend/.venv/Scripts/python.exe versions/04_end_to_end/stores_2x2.py search --mode replay
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

E2E_DIR = Path(__file__).resolve().parent
VERSIONS_DIR = E2E_DIR.parent
for _p in (str(VERSIONS_DIR), str(VERSIONS_DIR / "01_single_doc")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from _shared.datasets import BACKEND_DIR, CHUNKS_AUDIT_DIR, EMB_AUDIT_DIR, EXP_DIR, SNAPSHOTS_DIR, load_audit_chunks, load_chunks_jsonl, load_fb150, load_l2_dense  # noqa: E402
from _shared.gpu_client import QwenScoreStore, RemoteGPUClient, load_or_rebuild_audit_dense, load_remote_gpu_url  # noqa: E402
from _shared.metrics import eval_fb150_rankings  # noqa: E402
from _single_common import build_sliding_bge_chunks, ensure_fb150_query_vectors, get_bge_m3_tokenizer, rerank_fb150_stage, rrf_orders_weighted  # noqa: E402

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
_prev = os.getcwd()
os.chdir(BACKEND_DIR)
try:
    from app.modules.ingestion.chunker import FinancialChunkerService  # noqa: E402
finally:
    os.chdir(_prev)

PYMUPDF_PAGES = VERSIONS_DIR / "01_single_doc" / "v0_paper_baselines" / "work" / "parsed_pymupdf"
WORK = E2E_DIR / "work"
STORES_DIR = WORK / "stores"
EMB_DIR = WORK / "emb"
QWEN_SNAPSHOT = WORK / "qwen_scores_2x2.jsonl"
QWEN_SEEDS = (SNAPSHOTS_DIR / "qwen_scores_fb150.jsonl", EXP_DIR / "outputs" / "retrieval_audit" / "cache" / "fb150_qwen_scores.jsonl")
NEW_STORES = ("pymupdf_sliding", "pymupdf_structure", "production_parser_sliding")
ALL_STORES = NEW_STORES + ("st1024_chandra",)


@functools.lru_cache(maxsize=None)
def bge_tokens(text: str) -> int:
    return 0 if not text else len(get_bge_m3_tokenizer().encode(text, add_special_tokens=False))


@functools.lru_cache(maxsize=2)
def page_texts(source: str) -> Dict[str, List[Tuple[int, str]]]:
    """report -> [(page, text)] in page order."""
    out: Dict[str, List[Tuple[int, str]]] = {}
    if source == "pymupdf":
        for d in sorted(p for p in PYMUPDF_PAGES.iterdir() if (p / "pages").is_dir()):
            out[d.name] = [(int(f.stem.split("_")[1]), f.read_text(encoding="utf-8")) for f in sorted((d / "pages").glob("page_*.md"))]
    elif source == "production_parser":
        pages: Dict[str, Dict[int, List[str]]] = defaultdict(lambda: defaultdict(list))
        with open(CHUNKS_AUDIT_DIR / "st1024_chandra" / "chunks_eval_84.jsonl", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    c = json.loads(line)
                    pages[c["doc"]][int(c["pages"][0])].append(c["text"])
        out = {d: [(p, "\n\n".join(ts)) for p, ts in sorted(by_page.items())] for d, by_page in sorted(pages.items())}
    else:
        raise ValueError(source)
    assert len(out) == 84, f"{source}: {len(out)} reports"
    return out


def _structure(doc: str) -> List[Dict[str, Any]]:
    pages = []
    for p, text in page_texts("pymupdf")[doc]:
        md = re.sub(r"\n{3,}", "\n\n", text.replace("<!-- image -->", "")).strip()
        if md:
            pages.append({"page_number": p, "text": md})
    return [{"doc": doc, "chunk_id": c.chunk_id, "text": c.content, "tokens": c.token_count, "pages": [c.page],
             "tokens_per_page": {str(c.page): c.token_count}, "chunk_type": c.chunk_type}
            for c in FinancialChunkerService.chunk_document("nb", doc, pages, count_tokens=bge_tokens, size=1024)]


def build_store(name: str, docs: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    """The chunks of a store, in the chunking-audit record shape (doc, chunk_id, text, tokens, pages, tokens_per_page, chunk_type)."""
    if name == "pymupdf_structure":
        return [c for d in (docs or sorted(page_texts("pymupdf"))) for c in _structure(d)]
    source, prefix = {"pymupdf_sliding": ("pymupdf", "pm_s1024"), "production_parser_sliding": ("production_parser", "pp_s1024")}[name]
    by_doc = page_texts(source)
    doc_pages = [(d, by_doc[d]) for d in (docs or sorted(by_doc))]
    return [{"doc": c["doc_id"], "chunk_id": c["chunk_id"], "text": c["text"], "tokens": c["token_count"], "pages": c["source_pages"],
             "tokens_per_page": c["page_tok"], "chunk_type": c["chunk_type"]}
            for c in build_sliding_bge_chunks(None, size=1024, overlap=128, prefix=prefix, doc_pages=doc_pages)]


def store_path(name: str) -> Path:
    return CHUNKS_AUDIT_DIR / name / "chunks_eval_84.jsonl" if name == "st1024_chandra" else STORES_DIR / name / "chunks_eval_84.jsonl"


def load_store(name: str) -> List[Dict[str, Any]]:
    return load_audit_chunks(name, "eval_84") if name == "st1024_chandra" else load_chunks_jsonl(store_path(name))


def retrieve(name: str, mode: str = "replay", client: Optional[RemoteGPUClient] = None) -> Dict[str, Any]:
    """R3f on the report's own chunks. probe: count the chunk vectors and reranker pairs still missing, call nothing."""
    gold = load_fb150()
    chunks = load_store(name)
    if name == "st1024_chandra":
        dense, _ = load_or_rebuild_audit_dense(EMB_AUDIT_DIR / name / "eval_84", chunks)
        qwen = QwenScoreStore(SNAPSHOTS_DIR / "qwen_scores_fb150.jsonl", mode="replay")  # v3's own locked snapshot
    else:
        emb = EMB_DIR / name
        have = (emb / "dense.npy").exists() and load_l2_dense(emb)[1] == [c["chunk_id"] for c in chunks]
        if not have and mode != "live":
            return {"store": name, "chunks": len(chunks), "missing_vectors": len(chunks), "missing_pairs": None}
        dense, _ = load_or_rebuild_audit_dense(emb, chunks, rebuild=not have, local_out_dir=emb, client=client)
        qwen = QwenScoreStore(QWEN_SNAPSHOT, mode=mode, client=client, seed_paths=QWEN_SEEDS)
    qv = ensure_fb150_query_vectors(gold, SNAPSHOTS_DIR / "fb150_subqueries.json", SNAPSHOTS_DIR / "query_vectors_fb150.pkl", mode="replay")
    r2 = rrf_orders_weighted(dense, chunks, qv["dense"], qv["sub"], gold, store="single", top_n=200)
    _, fused, stats, pairs = rerank_fb150_stage(r2, chunks, gold, qwen, pool=20)
    if mode == "live" and name != "st1024_chandra":
        qwen.save_subset(pairs, QWEN_SNAPSHOT)  # merges with the pairs already in the file
    summary, rows = eval_fb150_rankings(fused, chunks, gold, primary_k=6)
    summary["rerank"] = stats
    return {"store": name, "chunks": len(chunks), "missing_vectors": 0, "missing_pairs": len(qwen.missing),
            "top6": {g["financebench_id"]: [chunks[int(j)]["chunk_id"] for j in fused[i][:6]] for i, g in enumerate(gold)},
            "metrics": summary, "rows": rows}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("action", choices=("build", "search"))
    ap.add_argument("--mode", choices=("replay", "probe", "live"), default="replay")
    ap.add_argument("--url", default="")
    ap.add_argument("--stores", nargs="*", default=list(NEW_STORES))
    a = ap.parse_args()
    if a.action == "build":
        for name in a.stores:
            chunks = build_store(name)
            path = store_path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks), encoding="utf-8")
            toks = [c["tokens"] for c in chunks]
            print(f"{name}: {len(chunks):,} chunks, tokens mean {sum(toks) / len(toks):.0f}, total {sum(toks):,} -> {path}")
        return
    client = RemoteGPUClient(load_remote_gpu_url(a.url)) if a.mode == "live" else None
    for name in a.stores:
        res = retrieve(name, a.mode, client)
        if res.get("metrics"):
            out = WORK / "retrieval" / name
            out.mkdir(parents=True, exist_ok=True)
            if a.mode != "probe":
                (out / "metrics.json").write_text(json.dumps(res["metrics"], indent=2, ensure_ascii=False), encoding="utf-8")
                (out / "per_question_R3f.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in res["rows"]), encoding="utf-8")
            sm = res["metrics"]["strict_metric"]
            print(f"{name}: chunks {res['chunks']:,} | missing reranker pairs {res['missing_pairs']:,} | compl@6 {sm['compl@6']} (page+text {sm.get('compl@6_page_text')}) strict R@6 {sm['strict_R@6']}")
        else:
            print(f"{name}: chunks {res['chunks']:,} | chunk vectors missing {res['missing_vectors']:,} (GPU) | reranker pairs: counted after the vectors exist")


if __name__ == "__main__":
    main()
