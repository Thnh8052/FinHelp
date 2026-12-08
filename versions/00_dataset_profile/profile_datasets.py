"""Generate authoritative dataset profile (DATASET_INTRODUCTION.md + dataset_manifest.json)
directly from the 2 canonical corpora:
  1. FinanceBench 150 (eval_84: 84 PDFs, 150 single-doc questions)
  2. Gold v2 200 (heldout_50: 50 PDFs, 200 multi-doc questions, company-level 140 dev / 60 test split)

0 GPU, 0 API. Deterministic from disk.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import fitz
import numpy as np

HERE = Path(__file__).resolve().parent
VERSIONS = HERE.parent
sys.path.insert(0, str(VERSIONS))

from _shared.datasets import (
    CHUNKS_AUDIT_DIR,
    DOCLING_PP_50,
    DOCLING_PP_84,
    DOCLING_RAW_84,
    EVAL_84_PDFS,
    FB150_GOLD,
    HELDOUT_50_PDFS,
    V2_CATALOG,
    V2_GOLD,
    V2_SPLIT_MANIFEST,
    list_pdfs,
    load_audit_chunks,
    load_catalog_v2,
    load_fb150,
    load_gold_v2,
    nd,
    sha256_file,
    sha256_file_list,
)
from _shared.manifest import git_commit


def infer_doc_type(stem: str) -> str:
    u = stem.upper()
    if "10K" in u or "ANNUALREPORT" in u:
        return "10-K / Annual Report"
    if "10Q" in u:
        return "10-Q"
    if "EARNINGS" in u:
        return "Earnings Release"
    if "8K" in u:
        return "8-K"
    return "Other"


def infer_year(stem: str) -> str:
    m = re.search(r"(20\d{2})", stem)
    return m.group(1) if m else "Unknown"


def scan_pdf_corpus(pdf_dir: Path) -> Dict[str, Any]:
    pdfs = list_pdfs(pdf_dir)
    pages_list: List[int] = []
    sizes_mb: List[float] = []
    doc_types = Counter()
    years = Counter()
    per_doc = []
    for p in pdfs:
        with fitz.open(p) as doc:
            n_pages = len(doc)
        sz = p.stat().st_size
        pages_list.append(n_pages)
        sizes_mb.append(sz / (1024 * 1024))
        dtype = infer_doc_type(p.stem)
        yr = infer_year(p.stem)
        doc_types[dtype] += 1
        years[yr] += 1
        per_doc.append({
            "file": p.name,
            "doc_id": p.stem,
            "pages": n_pages,
            "size_bytes": sz,
            "doc_type": dtype,
            "year": yr,
        })
    arr = np.array(pages_list, dtype=np.int64)
    return {
        "dir": str(pdf_dir),
        "n_pdfs": len(pdfs),
        "total_pages": int(arr.sum()),
        "pages_min": int(arr.min()),
        "pages_median": float(np.median(arr)),
        "pages_mean": round(float(arr.mean()), 1),
        "pages_p90": float(np.percentile(arr, 90)),
        "pages_max": int(arr.max()),
        "total_size_mb": round(float(sum(sizes_mb)), 2),
        "doc_types": dict(doc_types.most_common()),
        "years": dict(sorted(years.items())),
        "sha256_corpus": sha256_file_list(pdfs, pdf_dir),
        "docs": per_doc,
    }


def profile_fb150(fb_rows: List[Dict[str, Any]], pdf_stats: Dict[str, Any]) -> Dict[str, Any]:
    companies = sorted({r["company"] for r in fb_rows})
    doc_names = sorted({r["doc_name"] for r in fb_rows})
    pdf_stems = {nd(d["doc_id"]) for d in pdf_stats["docs"]}
    missing = sorted(d for d in doc_names if nd(d) not in pdf_stems)
    assert not missing, f"Missing FB150 PDFs: {missing}"

    q_types = Counter(r.get("question_type") or "unknown" for r in fb_rows)
    ev_pages_per_q = [len({e["evidence_page_num"] for e in (r.get("evidence") or []) if "evidence_page_num" in e}) for r in fb_rows]
    ev_items_total = sum(len(r.get("evidence") or []) for r in fb_rows)
    q_words = [len((r.get("question") or "").split()) for r in fb_rows]
    a_words = [len((r.get("answer") or "").split()) for r in fb_rows]

    st1024_chunks = load_audit_chunks("st1024", "eval_84")
    chandra_chunks = load_audit_chunks("st1024_chandra", "eval_84")
    return {
        "file": str(FB150_GOLD),
        "sha256": sha256_file(FB150_GOLD),
        "n_questions": len(fb_rows),
        "n_companies": len(companies),
        "n_unique_docs": len(doc_names),
        "question_types": dict(q_types),
        "single_page_questions": sum(1 for n in ev_pages_per_q if n == 1),
        "multi_page_questions": sum(1 for n in ev_pages_per_q if n >= 2),
        "ev_pages_distribution": dict(sorted(Counter(ev_pages_per_q).items())),
        "total_evidence_items": ev_items_total,
        "question_words_mean": round(float(np.mean(q_words)), 1),
        "answer_words_mean": round(float(np.mean(a_words)), 1),
        "chunks_st1024": len(st1024_chunks),
        "chunks_st1024_chandra": len(chandra_chunks),
        "chunks_st1024_chandra_tokens_median": int(np.median([c["token_count"] for c in chandra_chunks])),
    }


def profile_gold_v2(v2_rows: List[Dict[str, Any]], pdf_stats: Dict[str, Any], catalog: Dict[str, Any]) -> Dict[str, Any]:
    pdf_stems = {nd(d["doc_id"]) for d in pdf_stats["docs"]}
    ws_docs = {nd(d) for r in v2_rows for d in r.get("workspace", [])}
    req_docs = {nd(d) for r in v2_rows for d in r.get("required_docs", [])}
    assert ws_docs <= pdf_stems and req_docs <= pdf_stems, "Gold v2 references missing PDF"

    split_manifest = json.loads(V2_SPLIT_MANIFEST.read_text(encoding="utf-8"))
    dev_rows = [r for r in v2_rows if r["provenance"]["split"] == "dev"]
    test_rows = [r for r in v2_rows if r["provenance"]["split"] == "test"]
    scored = [r for r in v2_rows if any("evidence_page_num" in e for e in (r.get("evidence") or []))]
    behavior_only = [r for r in v2_rows if not any("evidence_page_num" in e for e in (r.get("evidence") or []))]

    # Verify zero company / required_doc leakage across splits
    dev_req = {nd(d) for r in dev_rows for d in r.get("required_docs", [])}
    test_req = {nd(d) for r in test_rows for d in r.get("required_docs", [])}
    assert not (dev_req & test_req), f"Doc leakage between dev and test: {dev_req & test_req}"

    def _split_counter(key: str) -> Dict[str, Dict[str, int]]:
        vals = sorted({str(r.get(key) or "unknown") for r in v2_rows})
        return {
            v: {
                "dev": sum(1 for r in dev_rows if str(r.get(key) or "unknown") == v),
                "test": sum(1 for r in test_rows if str(r.get(key) or "unknown") == v),
                "total": sum(1 for r in v2_rows if str(r.get(key) or "unknown") == v),
            }
            for v in vals
        }

    req_cnt = {
        str(k): {
            "dev": sum(1 for r in dev_rows if len(r.get("required_docs") or []) == k),
            "test": sum(1 for r in test_rows if len(r.get("required_docs") or []) == k),
            "total": sum(1 for r in v2_rows if len(r.get("required_docs") or []) == k),
        }
        for k in sorted({len(r.get("required_docs") or []) for r in v2_rows})
    }

    ev_all = [e for r in scored for e in (r.get("evidence") or []) if "evidence_page_num" in e]
    ev_primary = [e for e in ev_all if e.get("is_primary", True)]
    ev_types = Counter(e.get("evidence_type") or "unknown" for e in ev_all)
    q_words = [len((r.get("question") or "").split()) for r in v2_rows]
    a_words = [len((r.get("answer") or "").split()) for r in v2_rows]
    ws_sizes = [len(r.get("workspace") or []) for r in v2_rows]

    st1024_chunks = load_audit_chunks("st1024", "heldout_50")
    chandra_chunks = load_audit_chunks("st1024_chandra", "heldout_50")
    dev_companies = list(split_manifest.get("dev_companies", []))
    test_companies = list(split_manifest.get("test_companies", []))
    companies_all = sorted(set(dev_companies) | set(test_companies))
    assert len(companies_all) == len(dev_companies) + len(test_companies), "Company overlap in split_manifest"

    return {
        "file": str(V2_GOLD),
        "sha256": sha256_file(V2_GOLD),
        "split_manifest_sha256": sha256_file(V2_SPLIT_MANIFEST),
        "catalog_sha256": sha256_file(V2_CATALOG),
        "n_questions": len(v2_rows),
        "n_companies": len(companies_all),
        "n_dev_questions": len(dev_rows),
        "n_test_questions": len(test_rows),
        "n_scored_all": len(scored),
        "n_scored_dev": sum(1 for r in dev_rows if any("evidence_page_num" in e for e in (r.get("evidence") or []))),
        "n_scored_test": sum(1 for r in test_rows if any("evidence_page_num" in e for e in (r.get("evidence") or []))),
        "n_behavior_no_evidence": len(behavior_only),
        "n_behavior_dev": sum(1 for r in dev_rows if not any("evidence_page_num" in e for e in (r.get("evidence") or []))),
        "n_behavior_test": sum(1 for r in test_rows if not any("evidence_page_num" in e for e in (r.get("evidence") or []))),
        "dev_companies": split_manifest.get("dev_companies", []),
        "test_companies": split_manifest.get("test_companies", []),
        "dev_docs_count": len(dev_req),
        "test_docs_count": len(test_req),
        "zero_required_doc_leakage": True,
        "by_behavior": _split_counter("behavior"),
        "by_structure": _split_counter("structure"),
        "by_required_docs": req_cnt,
        "workspace_size_min": int(min(ws_sizes)),
        "workspace_size_max": int(max(ws_sizes)),
        "workspace_size_mean": round(float(np.mean(ws_sizes)), 2),
        "total_evidence_items": len(ev_all),
        "primary_evidence_items": len(ev_primary),
        "evidence_types": dict(ev_types),
        "question_words_mean": round(float(np.mean(q_words)), 1),
        "answer_words_mean": round(float(np.mean(a_words)), 1),
        "chunks_st1024": len(st1024_chunks),
        "chunks_st1024_chandra": len(chandra_chunks),
        "chunks_st1024_chandra_tokens_median": int(np.median([c["token_count"] for c in chandra_chunks])),
    }


def render_markdown(manifest: Dict[str, Any]) -> str:
    p84 = manifest["corpora"]["eval_84"]
    p50 = manifest["corpora"]["heldout_50"]
    fb = manifest["datasets"]["financebench_150"]
    v2 = manifest["datasets"]["gold_v2_200"]

    tot_pdfs = p84["n_pdfs"] + p50["n_pdfs"]
    tot_pages = p84["total_pages"] + p50["total_pages"]
    tot_mb = round(p84["total_size_mb"] + p50["total_size_mb"], 2)
    tot_qs = fb["n_questions"] + v2["n_questions"]
    tot_chunks_ch = fb["chunks_st1024_chandra"] + v2["chunks_st1024_chandra"]

    lines = [
        "# Giới Thiệu Bộ Dữ Liệu Đánh Giá (Tài Liệu PDF & Bộ Câu Hỏi)",
        "",
        f"> **Tạo tự động ngày:** `{manifest['generated_at']}` · **Backend commit:** `{manifest['backend_git_commit']}`  ",
        "> **Nguồn sinh số liệu:** `python versions/00_dataset_profile/profile_datasets.py` (0 GPU, 0 API — quét trực tiếp 134 tệp PDF gốc bằng PyMuPDF và 2 tệp câu hỏi chuẩn duy nhất sau khi đã loại bỏ toàn bộ bản Gold v1/v2 cũ).",
        "",
        "---",
        "",
        "## 1. Tổng Quan Hai Bộ Dữ Liệu Chính",
        "",
        "Hệ thống FinHelp (FinAnalyst-AI) được đánh giá định lượng trên **2 bộ dữ liệu chuẩn tách biệt**, phục vụ đúng 2 luồng vận hành lõi của kiến trúc RAG (**luồng một tài liệu** và **luồng nhiều tài liệu có Planner**), với tổng quy mô **`134` báo cáo tài chính PDF (`"
        + f"{tot_pages:,}"
        + f"` trang, `{tot_mb:.2f}` MB)** và **`{tot_qs}` câu hỏi chuẩn** (`{tot_chunks_ch:,}` chunk `st1024` sau bản parsing cuối `Chandra`).",
        "",
        "| Tiêu chí | Bộ 1: FinanceBench 150 (Nhánh 1 tài liệu) | Bộ 2: Gold v2 200 (Nhánh nhiều tài liệu) | Tổng cộng |",
        "|---|---:|---:|---:|",
        f"| **Kho tài liệu PDF** | **{p84['n_pdfs']} PDF** (`eval_84`, {fb['n_companies']} công ty) | **{p50['n_pdfs']} PDF** (`heldout_50`, {v2['n_companies']} công ty) | **{tot_pdfs} PDF** |",
        f"| **Tổng số trang PDF** | {p84['total_pages']:,} trang (TB {p84['pages_mean']}, trung vị {p84['pages_median']:.0f}, tối đa {p84['pages_max']}) | {p50['total_pages']:,} trang (TB {p50['pages_mean']}, trung vị {p50['pages_median']:.0f}, tối đa {p50['pages_max']}) | **{tot_pages:,} trang** |",
        f"| **Dung lượng kho PDF** | {p84['total_size_mb']:.2f} MB | {p50['total_size_mb']:.2f} MB | **{tot_mb:.2f} MB** |",
        f"| **Số chunk `st1024` (Docling / Chandra)** | {fb['chunks_st1024']:,} / **{fb['chunks_st1024_chandra']:,}** (trung vị {fb['chunks_st1024_chandra_tokens_median']} tok) | {v2['chunks_st1024']:,} / **{v2['chunks_st1024_chandra']:,}** (trung vị {v2['chunks_st1024_chandra_tokens_median']} tok) | **{tot_chunks_ch:,} chunks** |",
        f"| **Tổng số câu hỏi** | **{fb['n_questions']} câu** | **{v2['n_questions']} câu** ({v2['n_dev_questions']} dev / {v2['n_test_questions']} test) | **{tot_qs} câu** |",
        f"| **Câu có bằng chứng chấm Retrieval** | {fb['n_questions']} câu ({fb['single_page_questions']} đơn trang, {fb['multi_page_questions']} đa trang) | {v2['n_scored_all']} câu ({v2['n_scored_dev']} dev / {v2['n_scored_test']} test) | **{fb['n_questions'] + v2['n_scored_all']} câu** |",
        f"| **Câu hành vi từ chối / ngoài phạm vi** | 0 | **{v2['n_behavior_no_evidence']} câu** ({v2['n_behavior_dev']} dev / {v2['n_behavior_test']} test) | **{v2['n_behavior_no_evidence']} câu** |",
        f"| **Tổng số mục bằng chứng (`evidence`)** | {fb['total_evidence_items']} mục | {v2['total_evidence_items']} mục ({v2['primary_evidence_items']} bằng chứng chính) | **{fb['total_evidence_items'] + v2['total_evidence_items']} mục** |",
        f"| **Độ dài TB câu hỏi / đáp án** | {fb['question_words_mean']} từ / {fb['answer_words_mean']} từ | {v2['question_words_mean']} từ / {v2['answer_words_mean']} từ | — |",
        "",
        "---",
        "",
        "## 2. Chi Tiết Bộ 1: FinanceBench 150 (`eval_84` — Nhánh Một Tài Liệu)",
        "",
        "- **Nguồn gốc:** Bộ chuẩn mở công khai của bài báo *FinanceBench: A New Benchmark for Financial Question Answering (Islam et al., 2023)* (`financebench_open_source.jsonl`).",
        "- **Vai trò trong đồ án:** Làm thước đo chuẩn quốc tế để so sánh trực tiếp hệ thống với các baseline bài báo (*FinanceBench baseline* và *ChunkingPaper baseline*), đồng thời đo mức cải tiến từng thành phần ở bài toán tìm kiếm trong phạm vi 1 báo cáo (parser, chunking, embedding, reranker, sub-query).",
        f"- **Phân bố loại báo cáo (`{p84['n_pdfs']}` PDF):** " + ", ".join(f"{k}: **{v}**" for k, v in p84["doc_types"].items()) + ".",
        f"- **Khoảng thời gian báo cáo:** năm tài chính `{min(p84['years'])}` – `{max(p84['years'])}`.",
        f"- **Phân bố 3 nhóm câu hỏi (`150` câu):** " + ", ".join(f"`{k}`: **{v}**" for k, v in fb["question_types"].items()) + ".",
        f"- **Độ khó theo số trang bằng chứng:** **{fb['single_page_questions']} câu** nằm trên 1 trang và **{fb['multi_page_questions']} câu** đòi hỏi gom dữ kiện từ $\\ge 2$ trang khác nhau (lý do bắt buộc phải chấm `compl@6` bên cạnh `R@6`).",
        "",
        "---",
        "",
        "## 3. Chi Tiết Bộ 2: Gold v2 200 (`heldout_50` — Nhánh Nhiều Tài Liệu)",
        "",
        "- **Nguồn gốc & quy trình rà soát:** Bộ câu hỏi nhiều tài liệu tự xây dựng trên **50 báo cáo SEC độc lập** (không trùng với 84 file của FinanceBench), đã qua rà soát từng câu từ v1 lên v2 (sửa triệt để lỗi sự thật, công thức CFA, nhãn trang và viết lại 49 câu hướng vào thuyết minh/MD&A thay vì chỉ bảng báo cáo chính).",
        "- **Cách chia Dev / Test theo công ty (0 rò rỉ tài liệu đáp án):** Toàn bộ báo cáo của cùng một doanh nghiệp chỉ nằm ở một phía (`split_manifest.json` — `unit: company`), loại bỏ tình trạng rò rỉ công ty ở bản chia theo câu cũ:",
        f"  - **Tập phát triển (`dev`):** **{v2['n_dev_questions']} câu** ({v2['n_scored_dev']} có bằng chứng, {v2['n_behavior_dev']} hành vi không có dữ liệu/ngoài phạm vi), gồm **{len(v2['dev_companies'])} công ty** / **{v2['dev_docs_count']} tài liệu bắt buộc**.",
        f"  - **Tập kiểm tra (`test`):** **{v2['n_test_questions']} câu** ({v2['n_scored_test']} có bằng chứng, {v2['n_behavior_test']} hành vi không có dữ liệu/ngoài phạm vi), gồm **{len(v2['test_companies'])} công ty** / **{v2['test_docs_count']} tài liệu bắt buộc** (`{', '.join(v2['test_companies'])}`).",
        f"- **Phân bố loại báo cáo (`{p50['n_pdfs']}` PDF):** " + ", ".join(f"{k}: **{v}**" for k, v in p50["doc_types"].items()) + f" (năm `{min(p50['years'])}` – `{max(p50['years'])}`).",
        f"- **Kích thước không gian làm việc (`workspace`):** từ **{v2['workspace_size_min']} đến {v2['workspace_size_max']} tài liệu** mỗi câu hỏi (trung bình **{v2['workspace_size_mean']}** tài liệu/câu).",
        f"- **Phân loại bằng chứng (`{v2['total_evidence_items']}` mục):** " + ", ".join(f"`{k}`: **{v}**" for k, v in v2["evidence_types"].items()) + ".",
        "",
        "### 3.1 Phân bố theo hành vi mong đợi (`behavior`)",
        "",
        "| Hành vi | Dev | Test | Tổng |",
        "|---|---:|---:|---:|",
    ]
    for k, d in v2["by_behavior"].items():
        lines.append(f"| `{k}` | {d['dev']} | {d['test']} | **{d['total']}** |")

    lines += [
        "",
        "### 3.2 Phân bố theo hình dạng câu hỏi (`structure`)",
        "",
        "| Hình dạng câu hỏi | Dev | Test | Tổng |",
        "|---|---:|---:|---:|",
    ]
    for k, d in v2["by_structure"].items():
        lines.append(f"| `{k}` | {d['dev']} | {d['test']} | **{d['total']}** |")

    lines += [
        "",
        "### 3.3 Phân bố theo số lượng tài liệu bắt buộc (`required_docs`)",
        "",
        "| Số tài liệu bắt buộc | Dev | Test | Tổng |",
        "|---|---:|---:|---:|",
    ]
    for k, d in v2["by_required_docs"].items():
        lines.append(f"| {k} tài liệu | {d['dev']} | {d['test']} | **{d['total']}** |")

    lines += [
        "",
        "### 3.4 Lưu ý minh bạch về giới hạn dữ liệu (cần nêu rõ trong báo cáo)",
        "",
        "1. **Lệch phân bố giữa `dev` và `test`:** Do chia cứng theo công ty (9 công ty phía `test`), tỷ lệ câu `cross_year` ở `test` cao hơn `dev` trong khi nhóm `workspace_all` / `answer_all` chỉ nằm ở `dev`. Vì vậy mọi bảng kết quả Multi-Doc đều báo cáo tách biệt cả 3 cột `All / Dev / Test`.",
        "2. **Lịch sử tinh chỉnh tham số:** Tập `test` hiện tại chia theo công ty với 0 tài liệu đáp án trùng `dev`, nhưng một số siêu tham số chung của kiến trúc (như kích thước chunk `st1024`) đã được chọn khi các báo cáo này còn nằm trong bộ nghiên cứu v1 — điều này được ghi nhận trung thực như một giới hạn thiết kế.",
        "3. **Ngôn ngữ & phạm vi:** Cả 2 bộ đo chuẩn đều dùng báo cáo SEC và câu hỏi tiếng Anh. Các câu hành vi hệ thống mở rộng thêm sẽ được bổ sung ở bước sau.",
        "",
        "---",
        "",
        "## 4. Dấu Vân Tay Toàn Vẹn Dữ Liệu (`SHA-256`)",
        "",
        "| Thành phần | Quy mô | SHA-256 (16 ký tự đầu) |",
        "|---|---|---|",
        f"| `eval_84` PDFs | {p84['n_pdfs']} PDF ({p84['total_pages']:,} trang) | `{p84['sha256_corpus'][:16]}` |",
        f"| `heldout_50` PDFs | {p50['n_pdfs']} PDF ({p50['total_pages']:,} trang) | `{p50['sha256_corpus'][:16]}` |",
        f"| `financebench_open_source.jsonl` | {fb['n_questions']} câu | `{fb['sha256'][:16]}` |",
        f"| `multidoc_gold_200_v2_company_split.jsonl` | {v2['n_questions']} câu | `{v2['sha256'][:16]}` |",
        f"| `split_manifest.json` | 140 dev / 60 test | `{v2['split_manifest_sha256'][:16]}` |",
        f"| `catalog_vlm3.jsonl` | 50 tài liệu | `{v2['catalog_sha256'][:16]}` |",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    print("[1/3] Scanning 84 eval_84 PDFs and 50 heldout_50 PDFs with PyMuPDF...", flush=True)
    p84 = scan_pdf_corpus(EVAL_84_PDFS)
    p50 = scan_pdf_corpus(HELDOUT_50_PDFS)

    print("[2/3] Profiling FinanceBench 150 and Gold v2 200...", flush=True)
    fb_rows = load_fb150()
    v2_rows = load_gold_v2()
    cat = load_catalog_v2()
    fb_stats = profile_fb150(fb_rows, p84)
    v2_stats = profile_gold_v2(v2_rows, p50, cat)

    tz = dt.timezone(dt.timedelta(hours=7))
    manifest = {
        "generated_at": dt.datetime.now(tz).isoformat(timespec="seconds"),
        "backend_git_commit": git_commit(),
        "corpora": {"eval_84": p84, "heldout_50": p50},
        "datasets": {"financebench_150": fb_stats, "gold_v2_200": v2_stats},
        "parsing_dirs": {
            "docling_raw_84": str(DOCLING_RAW_84),
            "docling_pp_84": str(DOCLING_PP_84),
            "docling_pp_50": str(DOCLING_PP_50),
            "chunks_audit": str(CHUNKS_AUDIT_DIR),
        },
    }

    (HERE / "dataset_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "DATASET_INTRODUCTION.md").write_text(render_markdown(manifest), encoding="utf-8")
    print(f"[3/3] Wrote {HERE / 'dataset_manifest.json'} and {HERE / 'DATASET_INTRODUCTION.md'}", flush=True)
    print(
        f"Summary: {p84['n_pdfs']}+{p50['n_pdfs']}={p84['n_pdfs']+p50['n_pdfs']} PDFs "
        f"({p84['total_pages']+p50['total_pages']:,} pages), "
        f"{fb_stats['n_questions']}+{v2_stats['n_questions']}={fb_stats['n_questions']+v2_stats['n_questions']} questions.",
        flush=True,
    )


if __name__ == "__main__":
    main()
