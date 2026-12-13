"""Three 0-USD review tables for the thesis (no API, no GPU): reads stored results only.

  1. 95 % interval of page_compl for v4 (all / dev / test), bootstrap + Wilson.
  2. The 18 scored questions where v4 misses evidence: which page is missing, where its chunk was dropped, the judge grade.
  3. The 24 questions where the LLM judge and the machine grader disagree, with an empty column for the owner's decision.

  python review_tables.py   ->  production_multi_doc/results/REVIEW_TABLES.md
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
from _shared.stats import paired_bootstrap_ci  # noqa: E402

TRACE = HERE.parent / "02_multi_doc" / "score_trace" / "v4_winrank10_chandra" / "score_trace.jsonl"
OUT = HERE / "production_multi_doc" / "results" / "REVIEW_TABLES.md"
# Where an evidence chunk stopped, best first (score_trace statuses).
_ORDER = ["chosen", "cut_token_budget", "cut_question_keep", "cut_rel", "below_rerank_head"]


def proportion_ci(passes):
    """(rate %, bootstrap lo, hi, Wilson lo, hi): bootstrap reuses the paired helper against an all-zero run."""
    pct, lo, hi = paired_bootstrap_ci(passes, [0] * len(passes))
    w = binomtest(sum(passes), len(passes)).proportion_ci(confidence_level=0.95, method="wilson")
    return pct, lo, hi, round(100 * w.low, 2), round(100 * w.high, 2)


def missing_evidence(row):
    """[(doc, page, furthest status)] for evidence pages of required docs that no chosen evidence chunk covers."""
    out = []
    for d in row["docs"]:
        if not d.get("required"):
            continue
        ev = [c for c in d.get("chunks", []) if c.get("evidence")]
        for p in d.get("evidence_pages", []):
            st = [c["status"] for c in ev if p in c.get("pages", [])]
            if "chosen" in st:
                continue
            best = min(st, key=lambda s: _ORDER.index(s) if s in _ORDER else len(_ORDER)) if st else "not_in_candidates"
            out.append((d["doc"], p, best))
    return out


def _cell(text, n=260):
    t = " ".join(str(text or "").split()).replace("|", "/")
    return t if len(t) <= n else t[: n - 1] + "…"


def main():
    import judge  # reuses its loaders and the machine grader; no API call on import

    trace = [json.loads(line) for line in open(TRACE, encoding="utf-8")]
    scored = [r for r in trace if r["scored"]]
    golds, recs = judge._inputs()
    judged = judge._load(judge.JUDGED)

    lines = ["# Bảng rà soát 0 USD (đọc từ kết quả đã lưu, không gọi API)", "",
             f"Nguồn: `{TRACE.relative_to(HERE.parent).as_posix()}`, `04_end_to_end/production_multi_doc/results/answers.jsonl`, `judge_luna.jsonl`. Tạo bằng `04_end_to_end/review_tables.py`.", "",
             "## 1. Khoảng tin cậy 95 % của `page_compl` (v4 = production)", "",
             "| Tập | Số câu | Đạt | `page_compl` | Bootstrap 95 % | Wilson 95 % |", "|---|---|---|---|---|---|"]
    for name, rows in [("Toàn bộ", scored), ("Dev", [r for r in scored if r["split"] == "dev"]),
                       ("Test", [r for r in scored if r["split"] == "test"])]:
        p = [1 if r["page_pass"] else 0 for r in rows]
        pct, lo, hi, wlo, whi = proportion_ci(p)
        lines.append(f"| {name} | {len(p)} | {sum(p)} | {pct:.2f} % | [{lo:.2f}; {hi:.2f}] | [{wlo:.2f}; {whi:.2f}] |")
    lines += ["", "Bootstrap: 10.000 lần lấy mẫu lại, seed 20261130 (`_shared/stats.py`). Wilson: khoảng nhị thức, ổn hơn khi n nhỏ.", ""]

    miss = [r for r in scored if not r["page_pass"]]
    grades = Counter(judged.get(r["id"], {}).get("grade", "?") for r in miss)
    stat = Counter(s for r in miss for _, _, s in missing_evidence(r))
    lines += [f"## 2. {len(miss)} câu thiếu bằng chứng theo luật chặt (để đọc tay)", "",
              f"Mô hình chấm: {dict(grades)}. Trạng thái của trang thiếu (đoạn bằng chứng đi xa nhất tới đâu): {dict(stat)}.", "",
              "Trạng thái: `cut_rel` = bị loại vì điểm chấm lại < 0,2 × điểm cao nhất; `cut_token_budget` = hết ngân sách 13.000 token; "
              "`cut_question_keep` = làn câu hỏi gốc đã đủ 3 đoạn; `below_rerank_head` = không lọt vào phần được chấm lại; "
              "`not_in_candidates` = không có đoạn chứa trang đó trong ứng viên.", "",
              "| id | Tập | Câu hỏi | Trang thiếu (báo cáo, trang, trạng thái) | Mô hình chấm | Ghi chú của mô hình chấm | Bạn đọc tay: tìm hỏng thật? |",
              "|---|---|---|---|---|---|---|"]
    for r in miss:
        j = judged.get(r["id"], {})
        gap = "; ".join(f"{d} p.{p} ({s})" for d, p, s in missing_evidence(r)) or "(trang có, chữ không khớp luật 50 %)"
        lines.append(f"| {r['id']} | {r['split']} | {_cell(r['question'], 200)} | {gap} | {j.get('grade', '?')} | {_cell(j.get('note'), 200)} | |")

    dis = [i for i in recs if judged.get(i, {}).get("grade")
           and judge.disagrees(judged[i]["grade"], judge.machine_grade(golds[i], recs[i]))]
    lines += ["", f"## 3. {len(dis)} câu mô hình chấm và bộ chấm bằng code cho kết quả khác nhau", "",
              "Điền cột cuối: `đúng` hoặc `sai`. Số cuối = 181 − (số câu mô hình chấm `correct` mà bạn ghi `sai`) + (số câu mô hình chấm `incorrect` mà bạn ghi `đúng`).", "",
              "| id | Mô hình chấm | Code | Câu hỏi | Đáp án gold | Câu trả lời (tóm tắt) | Ghi chú của mô hình chấm | Bạn chốt |",
              "|---|---|---|---|---|---|---|---|"]
    for i in dis:
        j, rec, g = judged[i], recs[i], golds[i]
        machine = "đạt" if judge.machine_grade(g, rec) else "trượt"
        lines.append(f"| {i} | {j['grade']} | {machine} | {_cell(g['question'], 200)} | {_cell(g['answer'])} | "
                     f"{_cell(rec.get('short_answer') or judge.shown(rec))} | {_cell(j.get('note'), 200)} | |")

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT}  missing={len(miss)} disagreements={len(dis)}")


if __name__ == "__main__":
    main()
