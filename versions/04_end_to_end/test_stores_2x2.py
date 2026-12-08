"""Tests for 04_end_to_end/stores_2x2.py (written before the code, 04/12/2026): the three new chunk stores of the parser x chunking table
and the production single-report search run on them. 0 GPU, 0 API.
Run: backend/.venv/Scripts/python.exe -m pytest versions/04_end_to_end/test_stores_2x2.py -q"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

E2E_DIR = Path(__file__).resolve().parent
VERSIONS_DIR = E2E_DIR.parent
for p in (str(VERSIONS_DIR), str(E2E_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from _shared.datasets import BACKEND_DIR, CHUNKS_AUDIT_DIR  # noqa: E402

os.environ.setdefault("SECRET_KEY", "throwaway_key_for_tests_only_0412")
_prev = os.getcwd()
os.chdir(BACKEND_DIR)
try:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    import stores_2x2 as s2  # noqa: E402
    from app.modules.ingestion.chunker import FinancialChunkerService  # noqa: E402
finally:
    os.chdir(_prev)

DOC = "3M_2018_10K"


def _stored(method):
    out = {}
    with open(CHUNKS_AUDIT_DIR / method / "chunks_eval_84.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["doc"] == DOC:
                out.setdefault(r["pages"][0], []).append(r["text"])
    return out


def test_production_parser_pages_are_its_chunks_joined():
    pages = dict(s2.page_texts("production_parser")[DOC])
    want = {p: "\n\n".join(t) for p, t in _stored("st1024_chandra").items()}
    assert pages == want


def test_pymupdf_pages_are_the_v0_parse():
    pages = dict(s2.page_texts("pymupdf")[DOC])
    assert pages[60] == (s2.PYMUPDF_PAGES / DOC / "pages" / "page_060.md").read_text(encoding="utf-8")
    assert len(s2.page_texts("pymupdf")) == 84


def test_structure_store_is_the_production_chunker_on_pymupdf_pages():
    got = s2.build_store("pymupdf_structure", docs=[DOC])
    pages = []
    for p, text in s2.page_texts("pymupdf")[DOC]:
        md = re.sub(r"\n{3,}", "\n\n", text.replace("<!-- image -->", "")).strip()
        if md:
            pages.append({"page_number": p, "text": md})
    ref = FinancialChunkerService.chunk_document("nb", DOC, pages, count_tokens=s2.bge_tokens, size=1024)
    assert [(c["chunk_id"], c["text"], c["pages"]) for c in got] == [(r.chunk_id, r.content, [r.page]) for r in ref]


def test_sliding_stores_are_1024_token_windows_with_128_overlap():
    for name in ("pymupdf_sliding", "production_parser_sliding"):
        got = s2.build_store(name, docs=[DOC])
        assert got and all(c["tokens"] <= 1024 for c in got), name
        assert all(c["tokens"] == 1024 for c in got[:-1]), name  # every window but the last of a report is full
        assert sum(c["tokens_per_page"].get("60", 0) for c in got) > 0, name  # page tokens are counted per page


def test_search_path_reproduces_v3_production_single_doc():
    """The R3f path of this script on the existing st1024_chandra store gives v3's top 6, question by question (v3 = production, parity test 150/150)."""
    top = s2.retrieve("st1024_chandra", mode="replay")["top6"]
    v3 = {}
    with open(VERSIONS_DIR / "01_single_doc" / "v3_chandra_final" / "results" / "per_question_R3f.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            v3[r["id"]] = r["top_chunk_ids"][:6]
    assert top == v3
