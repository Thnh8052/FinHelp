"""Phase 5: Paired statistical significance audit (Bootstrap 95% CI + Exact Two-Sided Sign Test).

Reads per_question*.jsonl across Single-Doc (v0 -> v3) and Multi-Doc (v0 -> v4), computes
exact paired comparisons (+fix / -brk, Δpp, 95% CI, p-value), and saves JSON + Markdown reports.
Runs 100% locally (0 GPU, 0 API).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
VERSIONS_DIR = HERE.parent
if str(VERSIONS_DIR) not in sys.path:
    sys.path.insert(0, str(VERSIONS_DIR))

from _shared.stats import compare_binary_runs

SINGLE = VERSIONS_DIR / "01_single_doc"
MULTI = VERSIONS_DIR / "02_multi_doc"
OUT_DIR = HERE / "results"


def load_jsonl(path: Path) -> Optional[List[Dict[str, Any]]]:
    if not path.exists():
        return None
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def sig_stars(p: float) -> str:
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


def fmt_cmp(c: Dict[str, Any]) -> str:
    lo, hi = c["ci95"]
    sign = "+" if c["diff_pp"] >= 0 else ""
    return (
        f"{c['base_pct']:.2f}% → {c['new_pct']:.2f}% "
        f"({sign}{c['diff_pp']:.2f} pp, 95% CI [{lo:+.2f}, {hi:+.2f}], "
        f"+{c['fixed']}/-{c['broken']}, p={c['p_value']:.4f} {sig_stars(c['p_value'])})"
    )


def run_single_doc_tests() -> List[Dict[str, Any]]:
    pairs: List[Tuple[str, str, Path, Path]] = [
        ("BL1 → BL2 (Chunking: LC1024c vs Fixed 256tok)", "Paper baseline comparison",
         SINGLE / "v0_paper_baselines/results/per_question_BL1_fb_lc1024.jsonl",
         SINGLE / "v0_paper_baselines/results/per_question_BL2_cp_tok256.jsonl"),
        ("BL2 → L1 (Parser: PyMuPDF vs Docling raw)", "Isolates PDF parser",
         SINGLE / "v0_paper_baselines/results/per_question_BL2_cp_tok256.jsonl",
         SINGLE / "v1_docling_sliding/results/per_question_L1_docraw_tok256_bgebase.jsonl"),
        ("L1 → L1b (Embedder thuần: bge-base vs BGE-M3 trên 256tok)", "Isolates embedder with 0 truncation",
         SINGLE / "v1_docling_sliding/results/per_question_L1_docraw_tok256_bgebase.jsonl",
         SINGLE / "v1_docling_sliding/results/per_question_L1b_docraw_tok256_bgem3.jsonl"),
        ("L1b → L3 (Chunking thuần: 256tok vs Sliding 1024/128 trên BGE-M3)", "Isolates 1024/128 window with 0 truncation",
         SINGLE / "v1_docling_sliding/results/per_question_L1b_docraw_tok256_bgem3.jsonl",
         SINGLE / "v1_docling_sliding/results/per_question_L3_docraw_s1024_bgem3.jsonl"),
        ("L1 → L2 (Chẩn đoán cắt cụt: 1024/128 bị bge-base cắt 512tok)", "Confounded by 512-tok truncation; not pure chunking",
         SINGLE / "v1_docling_sliding/results/per_question_L1_docraw_tok256_bgebase.jsonl",
         SINGLE / "v1_docling_sliding/results/per_question_L2_docraw_s1024_bgebase.jsonl"),
        ("L2 → L3 (Gỡ cắt cụt 512tok + BGE-M3 trên Sliding 1024/128)", "Combined embedder + un-truncation gain",
         SINGLE / "v1_docling_sliding/results/per_question_L2_docraw_s1024_bgebase.jsonl",
         SINGLE / "v1_docling_sliding/results/per_question_L3_docraw_s1024_bgem3.jsonl"),
        ("L3 → v2/R0 (Structure-aware st1024 + postprocess)", "GỘP 2 yếu tố: sửa parser Docling (postprocess) + cắt st1024 (chưa tách)",
         SINGLE / "v1_docling_sliding/results/per_question_L3_docraw_s1024_bgem3.jsonl",
         SINGLE / "v2_st1024_rerank_subq/results/per_question_R0.jsonl"),
        ("v2/R0 → v2/R1f (+Qwen3-Reranker fusion)", "Isolates reranker alone",
         SINGLE / "v2_st1024_rerank_subq/results/per_question_R0.jsonl",
         SINGLE / "v2_st1024_rerank_subq/results/per_question_R1f.jsonl"),
        ("v2/R0 → v2/R2 (+DeepSeek SubQ RRF)", "Isolates query decomposition",
         SINGLE / "v2_st1024_rerank_subq/results/per_question_R0.jsonl",
         SINGLE / "v2_st1024_rerank_subq/results/per_question_R2.jsonl"),
        ("v2/R2 → v2/R3f (+Qwen3 fusion on SubQ)", "Isolates reranker on top of SubQ",
         SINGLE / "v2_st1024_rerank_subq/results/per_question_R2.jsonl",
         SINGLE / "v2_st1024_rerank_subq/results/per_question_R3f.jsonl"),
        ("v2/R3f → v3/R3f (+Chandra Hybrid Parsing)", "Isolates Chandra OCR rescue",
         SINGLE / "v2_st1024_rerank_subq/results/per_question_R3f.jsonl",
         SINGLE / "v3_chandra_final/results/per_question_R3f.jsonl"),
        ("TOTAL: BL1 → v3/R3f", "End-to-end Single-Doc improvement",
         SINGLE / "v0_paper_baselines/results/per_question_BL1_fb_lc1024.jsonl",
         SINGLE / "v3_chandra_final/results/per_question_R3f.jsonl"),
        ("TOTAL: BL2 → v3/R3f", "End-to-end vs ChunkingPaper baseline",
         SINGLE / "v0_paper_baselines/results/per_question_BL2_cp_tok256.jsonl",
         SINGLE / "v3_chandra_final/results/per_question_R3f.jsonl"),
    ]
    metric_fns: Dict[str, Callable[[Dict[str, Any]], bool]] = {
        "strict_R@6": lambda r: r["strict_R6"],
        "compl@6": lambda r: r["compl6"],
        "std_R@6": lambda r: r["std_R6"],
        "ctx_union_50": lambda r: r["ctx_union_50"],
    }
    out: List[Dict[str, Any]] = []
    for label, note, p_base, p_new in pairs:
        rb, rn = load_jsonl(p_base), load_jsonl(p_new)
        if rb is None or rn is None:
            out.append({"label": label, "note": note, "status": "missing_inputs"})
            continue
        res = {m: compare_binary_runs(rn, rb, metric_fn=fn) for m, fn in metric_fns.items()}
        out.append({"label": label, "note": note, "status": "ok", "metrics": res})
    return out


def run_multi_doc_tests() -> List[Dict[str, Any]]:
    pairs: List[Tuple[str, str, Path, Path]] = [
        ("v0a → v0b (Shared Dense vs Shared Dense+Qwen3)", "Reranker without planner",
         MULTI / "v0_shared_no_planner/old/results/per_question_v0a_dense.jsonl",
         MULTI / "v0_shared_no_planner/old/results/per_question_v0b_dense_qwen.jsonl"),
        ("v0b → v1 (No Planner vs Planner Baseline rr6)", "GỘP 3 yếu tố: tách theo bậc p1–p3 ở mục 2.3",
         MULTI / "v0_shared_no_planner/old/results/per_question_v0b_dense_qwen.jsonl",
         MULTI / "v1_planner_baseline/results/per_question.jsonl"),
        ("v1 → v2 (Planner rr6 vs Q13af + R5 + Hybrid + rel50)", "GỘP 8 yếu tố: tách theo bậc s0–s6 ở mục 2.3",
         MULTI / "v1_planner_baseline/results/per_question.jsonl",
         MULTI / "v2_planner_q13af_rel50/results/per_question.jsonl"),
        ("v2 → v3 (Q13af rel50 vs TK-49 Prod)", "GỘP 6 yếu tố: tách theo bậc t1–t5 ở mục 2.3",
         MULTI / "v2_planner_q13af_rel50/results/per_question.jsonl",
         MULTI / "v3_tk49_prod/results/per_question.jsonl"),
        ("v3 → v4 (TK-49 Docling vs winrank10 + Chandra)", "GỘP 2 yếu tố: tách theo bậc u1–u2 ở mục 2.3",
         MULTI / "v3_tk49_prod/results/per_question.jsonl",
         MULTI / "v4_winrank10_chandra/results/per_question.jsonl"),
        ("TOTAL: v0a → v4", "End-to-end Multi-Doc vs naive dense",
         MULTI / "v0_shared_no_planner/old/results/per_question_v0a_dense.jsonl",
         MULTI / "v4_winrank10_chandra/results/per_question.jsonl"),
        ("TOTAL: v1 → v4", "End-to-end Multi-Doc vs Planner v1",
         MULTI / "v1_planner_baseline/results/per_question.jsonl",
         MULTI / "v4_winrank10_chandra/results/per_question.jsonl"),
    ]
    out: List[Dict[str, Any]] = []
    for label, note, p_base, p_new in pairs:
        rb_all, rn_all = load_jsonl(p_base), load_jsonl(p_new)
        if rb_all is None or rn_all is None:
            out.append({"label": label, "note": note, "status": "missing_inputs"})
            continue
        rb_sc = [r for r in rb_all if "page" in r]
        rn_sc = [r for r in rn_all if "page" in r]
        splits = {
            "all": (rb_sc, rn_sc),
            "dev": ([r for r in rb_sc if r["split"] == "dev"], [r for r in rn_sc if r["split"] == "dev"]),
            "test": ([r for r in rb_sc if r["split"] == "test"], [r for r in rn_sc if r["split"] == "test"]),
        }
        sp_res = {sp_name: _multi_metrics(sn, sb) for sp_name, (sb, sn) in splits.items()}
        out.append({"label": label, "note": note, "status": "ok", "splits": sp_res})
    return out


def _full_docs(r: Dict[str, Any]) -> bool:
    return set(r["docs_required"]) <= set(r["docs_searched"])


def _multi_metrics(sn: List[Dict[str, Any]], sb: List[Dict[str, Any]]) -> Dict[str, Any]:
    res = {
        "page_compl": compare_binary_runs(sn, sb, metric_fn=lambda r: r["page"]["comp"]),
        "strict_compl": compare_binary_runs(sn, sb, metric_fn=lambda r: r["strict"]["comp"]),
        "ctx_slot": compare_binary_runs(sn, sb, metric_fn=lambda r: r["context_cov"]["slot_anypage_compl"]),
    }
    if sn and sb and all("docs_searched" in r for r in sn + sb):  # document level (runs made after 01/12/2026 record the searched documents)
        res["full_docs"] = compare_binary_runs(sn, sb, metric_fn=_full_docs)
    return res


def run_multi_doc_steps() -> List[Dict[str, Any]]:
    """The one-factor steps of 02_multi_doc/steps (each against its base) and the leave-one-out rows (each against v4)."""
    sys.path.insert(0, str(MULTI / "steps"))
    from run_steps import MILESTONE_DIRS, OUT as STEPS_OUT, STEPS  # noqa: E402

    def rows(sid: str) -> Optional[List[Dict[str, Any]]]:
        if sid in MILESTONE_DIRS:
            d, f = MILESTONE_DIRS[sid]
            return load_jsonl(MULTI / d / "results" / f)
        return load_jsonl(STEPS_OUT / sid / "per_question.jsonl")

    out: List[Dict[str, Any]] = []
    for st in STEPS:
        rn, rb = rows(st["id"]), rows(st["base"])
        if rn is None or rb is None:
            out.append({"id": st["id"], "base": st["base"], "group": st["group"], "label": st["factor"], "status": "missing_inputs"})
            continue
        sn, sb = [r for r in rn if "page" in r], [r for r in rb if "page" in r]
        out.append({"id": st["id"], "base": st["base"], "group": st["group"], "label": st["factor"], "milestone": st.get("milestone"),
                    "status": "ok", "all": _multi_metrics(sn, sb)})
    return out


def _short(c: Dict[str, Any]) -> str:
    return f"{c['diff_pp']:+.2f} pp (+{c['fixed']}/-{c['broken']}, p={c['p_value']:.4f} {sig_stars(c['p_value'])})"


def render_steps(step_res: List[Dict[str, Any]]) -> List[str]:
    head = ["| Bậc | So với | Yếu tố đổi (chỉ 1) | `page_compl` (trước → sau, Δ, 95% CI, +/−, p) | `ctx_slot` Δ | đủ tài liệu Δ |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |"]
    lines = ["", "### 2.3 Bậc thang con — mỗi bậc đổi đúng 1 yếu tố (`02_multi_doc/steps/`)", "",
             "> Đóng góp của một yếu tố trong chuỗi **phụ thuộc thứ tự thêm vào**; bảng 2.4 (bỏ từng yếu tố khỏi v4) cho đóng góp trong hệ cuối.",
             "> Bậc có dấu `= vN` tái tạo đúng từng đoạn của mốc vN (kiểm tra tự động).", ""] + head
    loo = ["", "### 2.4 Bỏ từng yếu tố khỏi v4 (so với v4)", ""] + head
    for it in step_res:
        tgt = loo if it["group"] == "loo" else lines
        name = it["id"] + (f" `= {it['milestone'].split('_')[0]}`" if it.get("milestone") else "")
        if it["status"] != "ok":
            tgt.append(f"| {name} | {it['base']} | {it['label']} | *(chưa chạy)* | — | — |")
            continue
        a = it["all"]
        fd = _short(a["full_docs"]) if "full_docs" in a else "—"
        tgt.append(f"| {name} | {it['base']} | {it['label']} | {fmt_cmp(a['page_compl'])} | {_short(a['ctx_slot'])} | {fd} |")
    return lines + loo


def render_markdown(single_res: List[Dict[str, Any]], multi_res: List[Dict[str, Any]], step_res: Optional[List[Dict[str, Any]]] = None) -> str:
    lines = [
        "# Kiểm Định Thống Kê Xuyên Suốt Các Version Retrieval",
        "",
        "> Phương pháp: **Paired Bootstrap 95% CI** (`B = 10.000`, `seed = 20261130`) + **Exact Two-Sided Binomial Sign Test** (`p-value`, cặp thay đổi `+fix / -brk`).",
        "> Ký hiệu ý nghĩa: `***` p < 0.001 | `**` p < 0.01 | `*` p < 0.05 | `ns` không có ý nghĩa thống kê ở mức α = 0.05.",
        "",
        "## 1. Nhánh 1 — Single-Doc (FinanceBench 150, n = 150)",
        "",
        "| Bước nâng cấp | `strict R@6` (Δpp, 95% CI, +fix/-brk, p) | `compl@6` (Δpp, 95% CI, +fix/-brk, p) | `ctx_union_50` (Δpp, p) |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for item in single_res:
        if item["status"] != "ok":
            lines.append(f"| {item['label']} | *(chưa có dữ liệu)* | — | — |")
            continue
        m = item["metrics"]
        cx = m["ctx_union_50"]
        cx_s = f"{cx['diff_pp']:+.2f} pp (p={cx['p_value']:.4f} {sig_stars(cx['p_value'])})"
        lines.append(f"| **{item['label']}** | {fmt_cmp(m['strict_R@6'])} | {fmt_cmp(m['compl@6'])} | {cx_s} |")

    lines += [
        "",
        "## 2. Nhánh 2 — Multi-Doc (Gold v2, n = 187 scored: 129 Dev / 58 Test)",
        "",
        "### 2.1 Toàn tập (`All`, n = 187)",
        "",
        "| Bước nâng cấp | `page_compl` All (Δpp, 95% CI, +fix/-brk, p) | `strict_compl` All (Δpp, p) | `ctx_slot` All (Δpp, p) |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for item in multi_res:
        if item["status"] != "ok":
            lines.append(f"| {item['label']} | *(chưa có dữ liệu)* | — | — |")
            continue
        a = item["splits"]["all"]
        sc, cx = a["strict_compl"], a["ctx_slot"]
        lines.append(
            f"| **{item['label']}** | {fmt_cmp(a['page_compl'])} | "
            f"{sc['base_pct']:.2f}% → {sc['new_pct']:.2f}% ({sc['diff_pp']:+.2f} pp, p={sc['p_value']:.4f} {sig_stars(sc['p_value'])}) | "
            f"{cx['base_pct']:.2f}% → {cx['new_pct']:.2f}% ({cx['diff_pp']:+.2f} pp, p={cx['p_value']:.4f} {sig_stars(cx['p_value'])}) |"
        )

    lines += [
        "",
        "### 2.2 Kiểm chứng tổng quát hóa trên tập `Test` (9 công ty độc lập, n = 58)",
        "",
        "| Bước nâng cấp | `page_compl` Dev (n=129) | `page_compl` Test (n=58) |",
        "| :--- | :--- | :--- |",
    ]
    for item in multi_res:
        if item["status"] != "ok":
            lines.append(f"| {item['label']} | *(chưa có dữ liệu)* | — |")
            continue
        dv = item["splits"]["dev"]["page_compl"]
        ts = item["splits"]["test"]["page_compl"]
        lines.append(f"| **{item['label']}** | {fmt_cmp(dv)} | {fmt_cmp(ts)} |")

    if step_res:
        lines += render_steps(step_res)
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    single_res = run_single_doc_tests()
    multi_res = run_multi_doc_tests()
    step_res = run_multi_doc_steps()
    payload = {"seed": 20261130, "n_boot": 10000, "single_doc": single_res, "multi_doc": multi_res, "multi_doc_steps": step_res}
    (OUT_DIR / "significance_report.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    md = render_markdown(single_res, multi_res, step_res)
    (OUT_DIR / "significance_report.md").write_text(md, encoding="utf-8")
    ok_s = sum(1 for x in single_res if x["status"] == "ok")
    ok_m = sum(1 for x in multi_res if x["status"] == "ok")
    print(f"[SAVED] {OUT_DIR / 'significance_report.md'} (Single-Doc {ok_s}/{len(single_res)}, Multi-Doc {ok_m}/{len(multi_res)})", flush=True)


if __name__ == "__main__":
    main()
