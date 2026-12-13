"""Phase 5: generate the Markdown reports from the measured results (no hand-copied number).

  - versions/01_single_doc/README.md                (FinanceBench 150: paper metric vs strict metric, every stage)
  - versions/01_single_doc/PAPER_BASELINE_COMPARISON.md, section 5 only (between the AUTO markers)
  - versions/02_multi_doc/README.md                 (Gold v2: milestones, document level, wrong plans, one-factor steps, leave-one-out,
                                                     evidence funnel, behaviour questions, cost, question shapes)
  - versions/README.md                              (overview: data, version history, how runs are scored, what is not measured, commands)
Reads results/metrics.json, 02_multi_doc/steps/results and 03_probabilistic_audit/results. 0 GPU, 0 API.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
SINGLE = HERE / "01_single_doc"
MULTI = HERE / "02_multi_doc"
AUDIT = HERE / "03_probabilistic_audit" / "results"
PROFILE = HERE / "00_dataset_profile" / "dataset_manifest.json"
STEPS = MULTI / "steps" / "results"
PROD_COMMIT = "d555b0c"


def _load(path: Path) -> Optional[Dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _pct(x: Optional[float]) -> str:
    return "—" if x is None else f"{x:.2f}%"


def _stars(p: float) -> str:
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "ns"


# ------------------------------------------------------------------------------------------------ single-doc
SINGLE_ROWS = [
    ("v0_paper_baselines", "variants", "BL1_fb_lc1024", "v0 / BL1: PyMuPDF + 1024 ký tự + bge-base *(cách của FinanceBench)*"),
    ("v0_paper_baselines", "variants", "BL2_cp_tok256", "v0 / BL2: PyMuPDF + 256 token + bge-base *(cách của ChunkingPaper)*"),
    ("v1_docling_sliding", "variants", "L1_docraw_tok256_bgebase", "v1 / L1: Docling thô + 256 token + bge-base"),
    ("v1_docling_sliding", "variants", "L1b_docraw_tok256_bgem3", "v1 / L1b: Docling thô + 256 token + BGE-M3"),
    ("v1_docling_sliding", "variants", "L2_docraw_s1024_bgebase", "v1 / L2: Docling thô + trượt 1024/128 + bge-base *(bị cắt 512 token)*"),
    ("v1_docling_sliding", "variants", "L3_docraw_s1024_bgem3", "v1 / L3: Docling thô + trượt 1024/128 + BGE-M3"),
    ("v2_st1024_rerank_subq", "stages", "R0", "v2 / R0: Docling đã sửa + st1024 + BGE-M3 (dense)"),
    ("v2_st1024_rerank_subq", "stages", "R1", "v2 / R1: + Qwen3 reranker (thứ tự thuần)"),
    ("v2_st1024_rerank_subq", "stages", "R1f", "v2 / R1f: + Qwen3 reranker (trộn RRF)"),
    ("v2_st1024_rerank_subq", "stages", "R2", "v2 / R2: + câu hỏi con DeepSeek (RRF 2:1)"),
    ("v2_st1024_rerank_subq", "stages", "R3", "v2 / R3: câu hỏi con + Qwen3 (thứ tự thuần)"),
    ("v2_st1024_rerank_subq", "stages", "R3f", "v2 / R3f: câu hỏi con + Qwen3 (trộn RRF)"),
    ("v3_chandra_final", "stages", "R0", "v3 / R0: kho Chandra + st1024 (dense)"),
    ("v3_chandra_final", "stages", "R1f", "v3 / R1f: + Qwen3 reranker (trộn RRF)"),
    ("v3_chandra_final", "stages", "R2", "v3 / R2: + câu hỏi con DeepSeek"),
    ("v3_chandra_final", "stages", "R3f", "**v3 / R3f (BẢN CUỐI): Chandra + câu hỏi con + Qwen3**"),
]


def _single_rows(store: str = "single") -> List[tuple]:
    out = []
    for folder, kind, key, label in SINGLE_ROWS:
        m = _load(SINGLE / folder / "results/metrics.json")
        if not m:
            continue
        if kind == "variants" and key in m.get("variants", {}):
            v = m["variants"][key]
            out.append((label, v["chunks"], v["stores"][store]))
        elif kind == "stages" and key in m.get("stores", {}).get(store, {}):
            out.append((label, m["chunks"], m["stores"][store][key]))
    return out


def build_single_doc_readme() -> str:
    lines = [
        "# Nhánh 1 — Một tài liệu (FinanceBench 150 câu / 84 PDF)",
        "",
        "> *File này do `versions/build_reports.py` sinh từ `results/metrics.json`; không sửa tay.*",
        "",
        "**Hai cách chấm** (cùng một kết quả tìm kiếm):",
        "- **Paper (`std`)**: trúng khi đúng file PDF và chunk giao bất kỳ trang bằng chứng nào — để so thẳng với FinanceBench (Islam et al., 2023) và ChunkingPaper (Jimeno Yepes et al., 2024).",
        "- **Strict**: một trang chỉ tính trúng khi chiếm **≥ 30 % token** của chunk; `compl@6` đòi **đủ mọi trang** bằng chứng trong 6 chunk đầu.",
        "- **Trang + chữ** (cùng luật Gold v2): mỗi đoạn văn bằng chứng phải có một chunk đúng trang chứa ≥ 50 % từ đặc trưng của nó (đoạn bằng chứng dưới 6 từ: chỉ cần đúng trang). Định nghĩa đủ: `versions/METRICS.md`.",
        "",
        "## 1. Kho `single` (đã chọn đúng 1 báo cáo, như người dùng thật)",
        "",
        "| Version / bước | Chunks | `std R@4` | `std R@6` | `std R@10` | `std R@4k tok` | `strict R@6` | `compl@6` | `compl@6` trang + chữ | `compl@6` nhiều trang | `MRR@10` | `nDCG@6` | `ctxU50` | Cắt mép @6 | Token @6 | Cặp rerank/câu |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for lbl, nch, s in _single_rows("single"):
        pm, st, cx, dg, bu = s["paper_metric"], s["strict_metric"], s["context_metric"], s["paper_vs_strict_diagnostics"], s["budget"]
        pairs = (s.get("rerank") or {}).get("rerank_pairs_per_q")
        lines.append(
            f"| {lbl} | {nch:,} | {pm['std_R@4']:.2f}% | {pm['std_R@6']:.2f}% | {pm['std_R@10']:.2f}% | {pm['std_R@4096tok']:.2f}% | "
            f"**{st['strict_R@6']:.2f}%** | **{st['compl@6']:.2f}%** | {_pct(st.get('compl@6_page_text'))} | {st['compl@6_multi']:.2f}% | {st['MRR@10']:.4f} | {st['nDCG@6']:.4f} | "
            f"{cx['ctx_union_50']:.2f}% | {dg['boundary_clipped_hits_k6']} | {bu['ctx_tok@6']:,.0f} | {pairs if pairs is not None else '—'} |"
        )
    lines += ["", "## 2. Kho `shared` (tìm chung 84 PDF, chưa chọn báo cáo)", "",
              "| Version / bước | `std R@6` | `std R@10` | `strict R@6` | `compl@6` | `ctxU50` |", "| :--- | ---: | ---: | ---: | ---: | ---: |"]
    for lbl, _, s in _single_rows("shared"):
        pm, st, cx = s["paper_metric"], s["strict_metric"], s["context_metric"]
        lines.append(f"| {lbl} | {pm['std_R@6']:.2f}% | {pm['std_R@10']:.2f}% | {st['strict_R@6']:.2f}% | {st['compl@6']:.2f}% | {cx['ctx_union_50']:.2f}% |")

    v3 = _load(SINGLE / "v3_chandra_final/results/metrics.json") or {}
    t = v3.get("live_timing")
    lines += [
        "",
        "## 3. Thời gian (chỉ đo ở bản cuối)",
        "",
        (f"- `v3 / R3f`, {t['sample_n']} câu chạy live không cache: reranker trung bình **{t['rerank_mean_s']} s**, trung vị {t['rerank_median_s']} s, p90 {t['rerank_p90_s']} s; "
         f"điểm live lệch điểm cache tối đa {t['cache_parity_max_abs_delta']}.") if t else "- *(chưa đo)*",
        "- Các bản cũ không đo thời gian (cần GPU chạy lại từng bản; không ảnh hưởng số chất lượng).",
        "",
        "## 4. Vì sao Paper và Strict lệch nhau",
        "",
        "1. **Cắt mép trang** (cột *Cắt mép @6*): chunk trượt qua 2 trang mang vài dòng cuối trang *p* vẫn được Paper tính trúng trang *p* dù không chứa bảng cần; Strict (≥ 30 % token) loại các trúng giả này.",
        "2. **Trúng 1 trang và đủ mọi trang**: `R@k` chỉ cần 1 trang; `compl@6` đòi đủ để mô hình tính được (câu cần 2+ trang).",
        "3. **Ngân sách cố định**: chunk 256 token ở Top-4 chỉ đọc ~1.000 token; st1024 giữ trọn bảng theo trang.",
        "",
        "> Kiểm định từng bước (Δ, 95 % CI, +/−, p): [significance_report.md](../03_probabilistic_audit/results/significance_report.md) mục 1.",
        "> Lưu ý: bước `L3 → v2/R0` **gộp 2 yếu tố** (sửa parser Docling + cắt st1024), chưa tách.",
        "> Đối chiếu với hai bài báo gốc: [PAPER_BASELINE_COMPARISON.md](PAPER_BASELINE_COMPARISON.md).",
        "",
    ]
    return "\n".join(lines)


def build_paper_section5() -> str:
    rows = [r for r in _single_rows("single") if r[0].startswith(("v1 / L1b", "v1 / L3", "v2 /", "v3 /", "**v3"))]
    lines = [
        "## 5. Các bản cải tiến của đồ án so với đỉnh của các bài báo",
        "",
        "> *Mục này do `versions/build_reports.py` sinh từ `results/metrics.json`.* Mốc bài báo: `Base 256 = 73,05 %`, `Chipper = 67,38 %`, "
        "`Chipper Agg = 84,40 %` (Page Accuracy @10, 2402.05131), `Kobeissi Oracle-Doc = 60 %` (PageRec@5). Kho đoạn Chandra được parse ở commit `9bab31e`.",
        "",
        "| Mốc | Chunks | `std R@6` | `std R@10` | `strict R@6` | `compl@6` | `MRR@10` | `ctxU50` |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for lbl, nch, s in rows:
        pm, st, cx = s["paper_metric"], s["strict_metric"], s["context_metric"]
        lines.append(f"| {lbl} | {nch:,} | {pm['std_R@6']:.2f}% | {pm['std_R@10']:.2f}% | {st['strict_R@6']:.2f}% | {st['compl@6']:.2f}% | {st['MRR@10']:.4f} | {cx['ctx_union_50']:.2f}% |")
    return "\n".join(lines) + "\n"


def update_paper_comparison() -> None:
    p = SINGLE / "PAPER_BASELINE_COMPARISON.md"
    text = p.read_text(encoding="utf-8")
    start, end = "<!-- AUTO:section5 -->", "<!-- /AUTO:section5 -->"
    block = f"{start}\n{build_paper_section5()}{end}\n"
    if start in text:
        text = re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n?", lambda _: block, text, flags=re.S)
    else:  # first run: replace the hand-written placeholder section 5 (to the end of the file)
        i = text.find("## 5.")
        text = (text[:i] if i >= 0 else text.rstrip() + "\n\n") + block
    p.write_text(text, encoding="utf-8")


# ------------------------------------------------------------------------------------------------ multi-doc
MILESTONES = [
    ("v0_shared_no_planner", "v0a_dense", "v0a", "Kho chung, chỉ dense, không planner (6 đoạn)"),
    ("v0_shared_no_planner", "v0b_dense_qwen", "v0b", "Kho chung, dense + Qwen3, không planner"),
    ("v1_planner_baseline", None, "v1", "Planner + tìm kiếm đời đầu (dense, trộn RRF 8, cứng 6 đoạn)"),
    ("v2_planner_q13af_rel50", None, "v2", "Q13af: BM25, Qwen 15, làn câu hỏi, R5, ngân sách 10+ đoạn / 8k, rel 0,5"),
    ("v3_tk49_prod", None, "v3", "TK-49: rel 0,2, 13k token cl100k, làn câu hỏi từng báo cáo, cửa sổ rerank"),
    ("v4_winrank10_chandra", None, "**v4 = production**", f"winrank K = 10 + kho Chandra (production `{PROD_COMMIT}`)"),
]


def _milestones() -> List[tuple]:
    out = []
    for folder, sub, short, what in MILESTONES:
        m = _load(MULTI / folder / "results/metrics.json")
        if m:
            out.append((short, what, m["variants"][sub] if sub else m["summary"], m.get("live_timing")))
    return out


def _sig() -> Dict[str, Any]:
    return _load(AUDIT / "significance_report.json") or {}


def build_multi_doc_readme() -> str:
    ms = _milestones()
    L = [
        "# Nhánh 2 — Nhiều tài liệu (Gold v2: 200 câu / 50 PDF)",
        "",
        "> *File này do `versions/build_reports.py` sinh; không sửa tay.* Chia dev/test **theo công ty** (không rò rỉ): 200 câu = 140 dev / 60 test, "
        "gồm **187 câu chấm bằng chứng** (129 dev / 58 test) và **13 câu hành vi** (không có dữ liệu để trả lời).",
        "> Mọi version dùng **cùng một bộ kế hoạch planner** (snapshot `gold_v2_plans.json`, prompt PROMPT_SUBQ_V3): khác nhau chỉ ở phần tìm kiếm sau planner.",
        "",
        "## 1. Các mốc (`page_compl` = đủ mọi trang bằng chứng trong các đoạn gửi cho mô hình)",
        "",
        "| Mốc | Thay đổi chính | `page_compl` All | Dev | Test | `strict_compl` | `page_R` | `ctx_slot` | Đoạn/câu | Token cl100k/câu | Cặp rerank/câu |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for short, what, s, _ in ms:
        a, d, t, b = s["all"], s["dev"], s["test"], s["budget"]
        L.append(f"| {short} | {what} | **{a['page_compl_pct']:.2f}%** ({a['page_compl_cnt']}) | {d['page_compl_pct']:.2f}% | {t['page_compl_pct']:.2f}% | "
                 f"{a['strict_compl_pct']:.2f}% | {a['page_R_pct']:.2f}% | {a['ctx_slot_pct']:.2f}% | {b['mean_chunks']:.2f} | {b['mean_ctx_cl100k']:,} | {b['asked_pairs_mean']:.1f} |")
    tm = [(short, t) for short, _, _, t in ms if t]
    L += ["", "**Thời gian** (live, không cache, chỉ đo ở bản cuối): " +
          ("; ".join(f"{sh}: trung bình {t['mean_s']} s, trung vị {t['median_s']} s, p90 {t['p90_s']} s trên {t['sample_n']} câu ({t['mean_pairs']} cặp rerank/câu)" for sh, t in tm) or "*(chưa đo)*"), ""]

    L += ["## 2. Chọn tài liệu (mức tài liệu, so với `required_docs` của gold)", "",
          "*Đủ* = mọi báo cáo cần đều được tìm; *khít* = đúng bằng các báo cáo cần; *thừa* = báo cáo tìm mà không cần (tốn lượt tìm và cặp rerank).", "",
          "| Mốc | Đủ tài liệu | Khít | Báo cáo/câu | Thừa/câu | Câu thiếu tài liệu |", "| :--- | ---: | ---: | ---: | ---: | ---: |"]
    for short, _, s, _ in ms:
        dr = (s.get("doc_routing") or {}).get("all")
        L.append(f"| {short} | " + (f"{dr['full_pct']:.2f}% | {dr['exact_pct']:.2f}% | {dr['docs_mean']:.2f} | {dr['extra_docs_mean']:.2f} | {dr['missing_cnt']} |" if dr else "— | — | — | — | — |"))
    L += ["", "### 2.1 Độ bền khi kế hoạch của planner sai (% đủ tài liệu)", "",
          "Kế hoạch cố ý làm sai (`experiments/scripts/gold_v2/make_wrong_plans_v2.py`): **k3** bỏ 1 báo cáo cần (4 lần rút), **k4** đổi 1 báo cáo, **k5** đổi tất cả. Chỉ R5 sửa được (v1 không có R5).", "",
          "| Mốc | k3_u0 | k3_u1 | k3_u2 | k3_u3 | k4 | k5 |", "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for short, _, s, _ in ms:
        rb = s.get("robustness_wrong_plans")
        if rb:
            L.append(f"| {short} | " + " | ".join(f"{rb[k]['full_pct']:.2f}% (n={rb[k]['n']})" if k in rb else "—" for k in ("k3_u0", "k3_u1", "k3_u2", "k3_u3", "k4", "k5")) + " |")

    steps = _sig().get("multi_doc_steps") or []
    summ = {p.parent.name: json.loads(p.read_text(encoding="utf-8"))["summary"] for p in STEPS.glob("*/metrics.json")}
    if steps:
        L += ["", "## 3. Bậc thang con: mỗi bậc đổi đúng 1 yếu tố (`steps/`)", "",
              "> Các bước giữa hai mốc từng **gộp nhiều yếu tố** (v1 → v2 gộp 8, v2 → v3 gộp 6). Ở đây mỗi bậc chỉ đổi một cài đặt so với bậc ghi ở cột *So với*, "
              "nên `+sửa/−hỏng` của bậc là đóng góp của **đúng yếu tố đó**. Bậc cuối của mỗi chuỗi tái tạo **từng đoạn** của mốc (`= vN`, kiểm tra tự động).",
              "> Đóng góp trong chuỗi phụ thuộc **thứ tự thêm vào**; bảng 3.2 (bỏ từng yếu tố khỏi v4) cho đóng góp trong hệ cuối.", "",
              "### 3.1 Thêm dần (v0b → v1 → v2 → v3 → v4)", ""]
        hdr = ["| Bậc | So với | Yếu tố đổi | `page_compl` | Δ (95% CI) | +sửa/−hỏng | p | `ctx_slot` Δ | Đoạn/câu | Cặp rerank/câu | Mất ở bước chọn đoạn |",
               "| :--- | :--- | :--- | ---: | :--- | :---: | :---: | ---: | ---: | ---: | ---: |"]
        L += hdr

        def row(it):
            if it["status"] != "ok":
                return f"| {it['id']} | {it['base']} | {it['label']} | *(chưa chạy)* | | | | | | | |"
            c, cs, s = it["all"]["page_compl"], it["all"]["ctx_slot"], summ.get(it["id"], {})
            name = it["id"] + (f" `= {it['milestone'].split('_')[0]}`" if it.get("milestone") else "")
            bu, ls = s.get("budget", {}), s.get("loss_stage_pct", {})
            return (f"| {name} | {it['base']} | {it['label']} | {c['new_pct']:.2f}% | {c['diff_pp']:+.2f} [{c['ci95'][0]:+.2f}, {c['ci95'][1]:+.2f}] | "
                    f"+{c['fixed']}/−{c['broken']} | {c['p_value']:.3f} {_stars(c['p_value'])} | {cs['diff_pp']:+.2f} | {bu.get('mean_chunks', 0):.2f} | "
                    f"{bu.get('asked_pairs_mean', 0):.1f} | {ls.get('cut_by_selection', 0):.2f}% |")
        L += [row(it) for it in steps if it["group"] == "chain"]
        L += ["", "### 3.2 Bỏ từng yếu tố khỏi v4 (so với v4)", ""] + hdr + [row(it) for it in steps if it["group"] == "loo"]
        L += ["", "*Bỏ kho Chandra* = bậc u1 so với u2 ở bảng 3.1.", ""]

    L += ["## 4. Phễu mất bằng chứng và 13 câu hành vi", "",
          "Mỗi trang bằng chứng được xếp vào bước đầu tiên làm mất nó: *không vào kho ứng viên* → *dưới phần reranker xem* → *bị cắt ở bước chọn đoạn* → *được chọn*.", "",
          "| Mốc | Được chọn | Cắt ở bước chọn đoạn | Dưới phần reranker xem | Không vào kho ứng viên | 13 câu hành vi: kế hoạch rỗng |",
          "| :--- | ---: | ---: | ---: | ---: | :--- |"]
    for short, _, s, _ in ms:
        ls, bh = s["loss_stage_pct"], s["behavior_summary"]
        L.append(f"| {short} | {ls['chosen']:.2f}% | {ls['cut_by_selection']:.2f}% | {ls['below_rerank_head']:.2f}% | {ls['not_in_pool']:.2f}% | {bh['empty_plan_count']}/{bh['n']} |")

    structs = sorted({k for _, _, s, _ in ms for k in s.get("by_structure", {})})
    L += ["", "## 5. Theo hình dạng câu hỏi (`page_compl`)", "", "| Hình dạng (n) | " + " | ".join(sh for sh, _, _, _ in ms) + " |",
          "| :--- | " + " | ".join("---:" for _ in ms) + " |"]
    for st in structs:
        n = next((s["by_structure"][st]["n"] for _, _, s, _ in ms if st in s.get("by_structure", {})), 0)
        L.append(f"| {st} ({n}) | " + " | ".join(_pct(s.get("by_structure", {}).get(st, {}).get("page_compl_pct")) for _, _, s, _ in ms) + " |")

    L += ["", "## 6. Bằng chứng cho các quyết định đã chốt", "",
          "[ablations/README.md](ablations/README.md): R5 đầy đủ và một làn câu hỏi; cách nhận tên công ty mới và cũ; G3 khóa phạm vi và G3 gợi ý; "
          "lỗi đo card của R5 (đã sửa 01/12/2026, v2–v4 trước ngày đó thấp hơn thực tế 1–2 câu).", "",
          "Kiểm định đầy đủ: [significance_report.md](../03_probabilistic_audit/results/significance_report.md) mục 2.", ""]
    return "\n".join(L)


# ------------------------------------------------------------------------------------------------ master
def build_master_readme() -> str:
    prof = _load(PROFILE)
    stab = _load(AUDIT / "stability_report.json")
    ms = {short: (s, t) for short, _, s, t in _milestones()}
    sd = {lbl: s for lbl, _, s in _single_rows("single")}
    L = [
        "# FinAnalyst-AI — đánh giá retrieval qua các version (`versions/`)",
        "",
        "> *File này do `versions/build_reports.py` sinh; không sửa tay.* Mỗi version là một thư mục riêng: `config.json`, `run.py`, `results/metrics.json`, "
        "`results/per_question*.jsonl` (kết quả từng câu), `results/run_manifest.json` (commit, gói, mã băm dữ liệu vào).",
        "",
        "> **Đã chốt 10/12/2026.** Các thư mục `00_dataset_profile` đến `05_latency` là số liệu cuối của đồ án: không sửa, không chạy đè. "
        "Chỉ được chạy lại ở chế độ replay để kiểm (`run_all_verify.py`, `04_end_to_end/replay_all.ps1`). "
        "Bộ dữ liệu mới (T2-RAGBench, FinDER, ...) nếu đo thì ghi vào thư mục mới `06_external/`, không trộn vào các bảng trên.",
        "",
        "| Thư mục | Nội dung |", "| :--- | :--- |",
        "| `00_dataset_profile/` | Mô tả 134 PDF và 350 câu hỏi |",
        "| `01_single_doc/` | Tìm kiếm một báo cáo (FinanceBench 150): baseline bài báo đến v3 |",
        "| `02_multi_doc/` | Tìm kiếm nhiều báo cáo (Gold v2 200): v0a đến v4 = production, các bậc một yếu tố |",
        "| `03_probabilistic_audit/` | Kiểm định thống kê, độ ổn định 3 lượt của planner / câu hỏi con |",
        "| `04_end_to_end/` | Câu trả lời cuối được judge chấm (350 câu) và độ ổn định của câu trả lời |",
        "| `05_latency/` | Độ trễ: tắt suy nghĩ ở bước tách câu hỏi, chế độ tool có máy tính |",
        "| `06_external/` | Dành cho bộ dữ liệu ngoài, đo sau ngày chốt |",
        "| `_shared/` | Code chấm (`metrics.py`, `stats.py`), cache LLM/GPU, kiểm chỉ số; định nghĩa: [METRICS.md](METRICS.md) |",
        "",
        "## 1. Dữ liệu",
        "",
    ]
    if prof:
        e84, h50 = prof["corpora"]["eval_84"], prof["corpora"]["heldout_50"]
        L += [f"- **{e84['n_pdfs'] + h50['n_pdfs']} PDF** ({e84['total_pages'] + h50['total_pages']:,} trang, {e84['total_size_mb'] + h50['total_size_mb']:.2f} MB): "
              f"`eval_84` ({e84['n_pdfs']} PDF, {e84['total_pages']:,} trang) cho nhánh một tài liệu, `heldout_50` ({h50['n_pdfs']} PDF, {h50['total_pages']:,} trang) cho nhánh nhiều tài liệu.",
              "- **350 câu hỏi**: 150 FinanceBench (một tài liệu) + 200 Gold v2 (nhiều tài liệu; 140 dev / 60 test chia theo công ty; 187 câu chấm bằng chứng + 13 câu hành vi).",
              "- Chi tiết: [00_dataset_profile/DATASET_INTRODUCTION.md](00_dataset_profile/DATASET_INTRODUCTION.md).", ""]

    def sline(key: str) -> str:
        s = next((v for k, v in sd.items() if k.startswith(key)), None)
        return f"{s['strict_metric']['strict_R@6']:.2f}% / {s['strict_metric']['compl@6']:.2f}%" if s else "—"

    def mline(short: str) -> str:
        v = ms.get(short)
        return f"{v[0]['all']['page_compl_pct']:.2f}% ({v[0]['all']['page_compl_cnt']})" if v else "—"

    L += [
        "## 2. Lịch sử version (kết quả chính)",
        "",
        "**Nhánh 1 — một tài liệu** (FinanceBench, kho `single`; `strict R@6` / `compl@6`):",
        "",
        "| Version | Thay đổi | Kết quả |", "| :--- | :--- | ---: |",
        f"| v0 / BL1 | Cách của bài FinanceBench (PyMuPDF, 1024 ký tự, bge-base) | {sline('v0 / BL1')} |",
        f"| v1 / L3 | Docling + trượt 1024/128 + BGE-M3 | {sline('v1 / L3')} |",
        f"| v2 / R0 | Docling đã sửa + chia theo trang st1024 | {sline('v2 / R0')} |",
        f"| v2 / R1 | + Qwen3 reranker | {sline('v2 / R1:')} |",
        f"| v2 / R3f | + câu hỏi con DeepSeek | {sline('v2 / R3f')} |",
        f"| **v3 / R3f** | + kho Chandra (sửa trang scan / bảng hỏng) — **bản cuối** | {sline('**v3 / R3f')} |",
        "",
        "**Nhánh 2 — nhiều tài liệu** (Gold v2, 187 câu; `page_compl`):",
        "",
        "| Version | Thay đổi | Kết quả |", "| :--- | :--- | ---: |",
    ] + [f"| {short} | {what} | {mline(short)} |" for _, _, short, what in MILESTONES] + [
        "",
        f"`v4` **trùng production** `{PROD_COMMIT}` (G3 chỉ gợi ý, planner + R5 bổ sung). Đóng góp **từng yếu tố** của mỗi bước: "
        "[02_multi_doc/README.md](02_multi_doc/README.md) mục 3.",
        "",
        "## 3. Quy trình chạy và chấm",
        "",
        "1. **Chạy**: mỗi `run.py` dựng lại đúng cấu hình của version (cài đặt production trong `backend/app/core/config.py`, code tìm kiếm production `hybrid_search.py`, "
        "`catalog_route.r5`), chạy trên toàn bộ câu hỏi, ghi kết quả từng câu.",
        "2. **Cache (chạy lại không cần GPU/API)**: kế hoạch planner và câu hỏi con (DeepSeek), vector câu hỏi (BGE-M3), điểm reranker (Qwen3) được khóa trong "
        "`_shared/snapshots/`. `--mode replay` (mặc định) chỉ đọc cache → số **khớp 0,00**; `--mode live` gọi GPU/LLM thật và có thể lưu thêm vào cache.",
        "3. **Chấm** (`_shared/metrics.py`, so với trang bằng chứng của gold):",
        "   - `std R@k` / `strict R@k`: có ít nhất 1 trang bằng chứng trong k đoạn đầu (strict: trang chiếm ≥ 30 % token của đoạn).",
        "   - `compl@6` / `page_compl`: **đủ mọi** trang bằng chứng trong các đoạn gửi cho mô hình (điều kiện để tính được đáp án).",
        "   - `ctx_slot`: mỗi số/khái niệm gold cần đều xuất hiện trong các đoạn (không phụ thuộc số trang).",
        "   - Mức tài liệu: *đủ / khít / thừa* báo cáo so với `required_docs`; độ bền khi kế hoạch sai (k3/k4/k5).",
        "   - Chi phí: số đoạn, token cl100k gửi đi, cặp rerank; thời gian live chỉ ở bản cuối.",
        "4. **So sánh**: bootstrap ghép cặp 95 % CI (10.000 lần, seed 20261130) + kiểm định dấu chính xác (+sửa/−hỏng) — "
        "[significance_report.md](03_probabilistic_audit/results/significance_report.md).",
        "5. **Xác suất của LLM**: planner/câu hỏi con gọi 3 lần độc lập trên 30 câu — "
        "[stability_report.md](03_probabilistic_audit/results/stability_report.md); 30 câu chọn ngẫu nhiên để xem tận mắt — "
        "[spotcheck_demo.html](03_probabilistic_audit/results/spotcheck_demo.html).",
        "6. **Kiểm tái lập**: `run_all_verify.py` chạy lại mọi version và mọi bậc ở chế độ replay, mọi số cũ phải giữ nguyên.",
        "7. **Log chi tiết** (mỗi lần chạy ghi đè):",
        "   - `<version>/results/run.log`: commit, chế độ chạy, cấu hình, cài đặt hiệu lực, từng file đầu vào (kích thước, sha256, số dòng), "
        "dùng cache (tra từ cache / chấm trên GPU / còn thiếu), **mỗi câu một dòng** (báo cáo đã tìm và cần tìm, số đoạn, token, cặp rerank, "
        "PASS/FAIL, trang bằng chứng mất ở bước nào; nhiều tài liệu: kế hoạch planner và báo cáo R5 thêm), log nội bộ của backend, tóm tắt, thời gian.",
        "   - `02_multi_doc/steps/results/steps_run.log`: mỗi bậc một dòng (Δ so với bậc trước, +sửa/−hỏng, thời gian); chi tiết ở `<bậc>/run.log`.",
        "   - `verify.log`: lệnh, mã thoát, thời gian, PASS/FAIL của từng version; khi lệch thì liệt kê từng chỉ số `cũ -> mới`.",
        "8. **Vết điểm từng chunk** (`02_multi_doc/score_trace.py --version <v2|v3|v4>`): mỗi câu, mỗi báo cáo, mỗi chunk các lượt tìm đã xem: hạng ở bước tìm đầu, "
        "cosine, điểm Qwen, tỉ lệ so với điểm cao nhất của lượt tìm, có chứa trang bằng chứng không, và **luật đầu tiên làm nó rơi** (ngoài phần reranker xem / "
        "rel / làn câu hỏi giữ 3 / trần số đoạn / ngân sách token). Quyết định tính lại khớp production ở mọi câu. "
        "Trang xem: `02_multi_doc/score_trace/<version>/score_trace.html`.",
        "",
    ]
    if stab:
        s3 = stab["single_doc"]["R3f"]["metrics"]["compl@6"]
        m4 = stab["multi_doc"]["v4_winrank10_chandra"]["metrics"]["page_compl"]
        L += ["## 4. Độ ổn định qua 3 lượt LLM", "",
              f"- Một tài liệu `v3/R3f` (`compl@6`, 30 câu): **{s3['mean_pct']:.2f}% ± {s3['std_pct']:.2f}%**, cùng kết quả cả 3 lượt: {s3['agreement_3of3_cnt']}.",
              f"- Nhiều tài liệu `v4` (`page_compl`, 30 câu test): **{m4['mean_pct']:.2f}% ± {m4['std_pct']:.2f}%**, cùng kết quả cả 3 lượt: {m4['agreement_3of3_cnt']}.", ""]
    L += [
        "## 5. Câu trả lời cuối (end-to-end, giai đoạn A 10/12/2026)",
        "",
        "Tìm kiếm đọc từ cache ở trên, bước viết câu trả lời production (`deepseek-flash`, chế độ tool, prompt v5), một judge `gpt-6-luna` chấm cả hai bộ "
        "(sai số 2 %, đúng / sai / không trả lời, kèm nguyên nhân). Chi tiết, lệnh chạy lại: [04_end_to_end/README.md](04_end_to_end/README.md).",
        "",
        "| Bộ | Đúng | Sai | Không trả lời |", "| :--- | ---: | ---: | ---: |",
        "| FinanceBench 150 | 123 (82,0 %) | 24 | 3 |",
        "| Gold v2 200 (dev 131/140, test 50/60) | 181 (90,5 %) | 19 | 0 |",
        "| Gộp 350 | 304 (86,9 %) | 43 | 3 |",
        "",
        "Độ ổn định của câu trả lời (cùng đoạn, 3 lượt, mẫu 30 + 30): FinanceBench 84,4 % ± 3,1 điểm, Gold v2 test 86,7 % ± 2,7 điểm (khoảng ±5–6 câu trên 350). "
        "Độ trễ (chế độ tool so với bật suy nghĩ): [05_latency/](05_latency/).",
        "",
        "## 6. Chưa đo (nêu rõ trong báo cáo)",
        "",
        "- **Chấm tay**: 60 câu (30 + 30) để đo độ đồng ý giữa người và judge.",
        "- **Các đời prompt planner**: mọi version dùng cùng một bộ kế hoạch; đo đời prompt cũ cần gọi lại DeepSeek (~0,2 USD mỗi đời).",
        "- **Thời gian của các bản cũ**: chỉ bản cuối của mỗi nhánh được đo live.",
        "- **Một tài liệu, bước `L3 → v2/R0`** gộp sửa parser + cắt st1024 (cần nhúng lại một kho mới để tách).",
        "",
        "## 7. Lệnh (từ `FinAnalyst-AI_production/`)",
        "",
        "```powershell",
        "$py = 'backend\\.venv\\Scripts\\python.exe'",
        "# Chạy lại toàn bộ từ cache, 0 GPU / 0 API (khoảng 20-30 phút)",
        "& $py versions/run_all_verify.py",
        "# Thống kê, demo 30 câu, báo cáo",
        "& $py versions/03_probabilistic_audit/statistical_tests.py",
        "& $py versions/03_probabilistic_audit/spotcheck_sample.py",
        "& $py versions/build_reports.py",
        "# Một version / các bậc một yếu tố",
        "& $py versions/02_multi_doc/v4_winrank10_chandra/run.py --mode replay",
        "& $py versions/02_multi_doc/steps/run_steps.py --mode replay",
        "# Đếm cặp rerank còn thiếu (0 GPU), rồi chấm chúng trên GPU",
        "& $py versions/02_multi_doc/steps/run_steps.py --mode probe",
        "& $py versions/02_multi_doc/steps/run_steps.py --mode live --url <REMOTE_GPU_URL>",
        "# Câu trả lời cuối: kiểm lại 6 lượt từ cache, 0 USD (PowerShell, khoảng 3 phút)",
        "& versions/04_end_to_end/replay_all.ps1",
        "```",
        "",
    ]
    return "\n".join(L)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    (SINGLE / "README.md").write_text(build_single_doc_readme(), encoding="utf-8")
    update_paper_comparison()
    (MULTI / "README.md").write_text(build_multi_doc_readme(), encoding="utf-8")
    (HERE / "README.md").write_text(build_master_readme(), encoding="utf-8")
    print("[SAVED] versions/README.md, 01_single_doc/README.md (+ PAPER_BASELINE_COMPARISON section 5), 02_multi_doc/README.md", flush=True)


if __name__ == "__main__":
    main()
