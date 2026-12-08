"""VT-12g, plan A (owner approved 08/12/2026, about 1.7 USD): tool mode version 3, no plan (backend feat/latency-step1 06d8a8e; owner's choice 08/12)
on the end-to-end sets whose thinking-on answers are stored in versions/04_end_to_end, plus 20 Vietnamese questions in both modes.

  --part single  FinanceBench 150, production_single_doc excerpts (e2e.py) -> results/a_single (graded like 04: by a sub-agent)
  --part multi   Gold v2 200 (e2e.py)                                       -> results/a_multi  (judged by judge.py, as 04)
  --part vi      20 FinanceBench questions translated to Vietnamese, the same excerpts, modes think and tool interleaved -> results/a_vi.json
  --pilot N      only N questions (a fixed sample) of single / multi
"""
import argparse
import asyncio
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as vt12  # noqa: E402

VI = {  # translated by hand; the meaning, period and requested rounding kept, no hint added
    "financebench_id_02608": "Theo báo cáo kết quả kinh doanh, biên lợi nhuận ròng trung bình 3 năm FY2015 - FY2017 (tính theo %) của Best Buy là bao nhiêu? Trả lời theo đơn vị phần trăm, làm tròn một chữ số thập phân.",
    "financebench_id_02981": "Dựa vào báo cáo kết quả kinh doanh, biên lợi nhuận hoạt động chưa điều chỉnh trung bình 3 năm FY2019 - FY2021 của Corning là bao nhiêu %? Làm tròn một chữ số thập phân.",
    "financebench_id_03029": "Chi tiêu vốn (capex) năm FY2018 của 3M là bao nhiêu triệu USD? Trả lời dựa trên báo cáo lưu chuyển tiền tệ.",
    "financebench_id_03031": "Vốn lưu động ròng năm FY2021 của Lockheed Martin là bao nhiêu? Vốn lưu động ròng được định nghĩa là tổng tài sản ngắn hạn trừ tổng nợ ngắn hạn. Trả lời theo triệu USD, chỉ dùng bảng cân đối kế toán.",
    "financebench_id_03069": "Dựa trên báo cáo kết quả kinh doanh và báo cáo lưu chuyển tiền tệ, tỷ lệ khấu hao và phân bổ (D&A lấy từ báo cáo lưu chuyển tiền tệ) trên doanh thu năm FY2015 của AMD là bao nhiêu %?",
    "financebench_id_03282": "Tổng nợ ngắn hạn cuối năm FY2017 của Netflix là bao nhiêu triệu USD? Dựa chủ yếu vào bảng cân đối kế toán.",
    "financebench_id_03471": "Chỉ dựa vào bảng cân đối kế toán, hệ số vốn lưu động năm FY2020 của General Mills là bao nhiêu? Hệ số vốn lưu động = tổng tài sản ngắn hạn chia tổng nợ ngắn hạn. Làm tròn hai chữ số thập phân.",
    "financebench_id_03473": "ROA năm FY2017 của Coca Cola là bao nhiêu? ROA = lợi nhuận ròng FY2017 / (tổng tài sản bình quân giữa FY2016 và FY2017). Làm tròn hai chữ số thập phân, dựa vào bảng cân đối kế toán và báo cáo kết quả kinh doanh.",
    "financebench_id_03620": "EBITDA chưa điều chỉnh trừ capex năm FY2022 của PepsiCo là bao nhiêu? EBITDA chưa điều chỉnh = lợi nhuận hoạt động chưa điều chỉnh + khấu hao và phân bổ (lấy từ báo cáo lưu chuyển tiền tệ). Trả lời theo triệu USD.",
    "financebench_id_03718": "Tốc độ tăng trưởng kép (CAGR) 2 năm của tổng doanh thu Lockheed Martin từ FY2020 đến FY2022 là bao nhiêu %? Làm tròn một chữ số thập phân, dựa chủ yếu vào báo cáo kết quả kinh doanh.",
    "financebench_id_03838": "Tốc độ tăng tổng doanh thu FY2019 - FY2020 của Block (trước đây là Square) là bao nhiêu %? Làm tròn một chữ số thập phân, chỉ dùng báo cáo kết quả kinh doanh.",
    "financebench_id_03849": "Trung bình 3 năm FY2018 - FY2020 của tỷ lệ capex trên doanh thu của MGM Resorts là bao nhiêu %? Làm tròn một chữ số thập phân, dựa vào báo cáo lưu chuyển tiền tệ và báo cáo kết quả kinh doanh.",
    "financebench_id_03856": "Hệ số dòng tiền hoạt động năm FY2017 của Adobe là bao nhiêu? Hệ số này = dòng tiền từ hoạt động kinh doanh / tổng nợ ngắn hạn. Làm tròn hai chữ số thập phân.",
    "financebench_id_03882": "Khoản phải thu thuần cuối năm FY2020 của Amcor là bao nhiêu triệu USD? Chỉ dùng bảng cân đối kế toán.",
    "financebench_id_00005": "Corning có vốn lưu động dương dựa trên số liệu FY2022 không? Nếu vốn lưu động không phải chỉ số hữu ích hoặc phù hợp với công ty này, hãy nói rõ và giải thích vì sao.",
    "financebench_id_00070": "American Water Works có vốn lưu động dương dựa trên số liệu FY2022 không? Nếu vốn lưu động không phải chỉ số hữu ích hoặc phù hợp với công ty này, hãy nói rõ và giải thích vì sao.",
    "financebench_id_00080": "Paypal có vốn lưu động dương dựa trên số liệu FY2022 không? Nếu vốn lưu động không phải chỉ số hữu ích hoặc phù hợp với công ty này, hãy nói rõ và giải thích vì sao.",
    "financebench_id_00222": "Dựa trên hệ số thanh toán nhanh năm FY22, AMD có tình hình thanh khoản khá lành mạnh không? Nếu hệ số thanh toán nhanh không phù hợp để đo thanh khoản, hãy nói rõ và giải thích vì sao.",
    "financebench_id_00288": "Tiền và các khoản tương đương tiền có giảm giữa FY2023 và quý 2 năm FY2024 không?",
    "financebench_id_00438": "Biên lợi nhuận hoạt động của Adobe có đang cải thiện tính đến FY2022 không? Nếu biên lợi nhuận hoạt động không phải chỉ số hữu ích cho một công ty như vậy, hãy nói rõ và giải thích vì sao.",
}


def setup():
    settings, generator, llm_client, _ = vt12.setup_backend()  # worktree backend first on sys.path, cwd backend/ (.env)
    from app.modules.generation import calculator
    assert not hasattr(calculator, "PLANS") and '"required"' in Path(calculator.__file__).read_text(encoding="utf-8"), "not the version-3 worktree backend"
    sys.path.insert(0, str(HERE.parent.parent / "04_end_to_end"))
    import e2e
    assert e2e.generator is generator
    return settings, generator, llm_client, calculator, e2e


def e2e_part(e2e, settings, run_name, out_name, pilot, max_usd):
    settings.ANSWER_MODE = "tool"
    rows = e2e.load_gold_v2() if run_name == e2e.MULTI else e2e.load_fb150()
    rows = e2e.pilot_sample(rows, pilot) if pilot else rows
    out = HERE / "results" / out_name
    out.mkdir(parents=True, exist_ok=True)
    old = HERE.parent.parent / "04_end_to_end" / run_name / "results" / "unlisted.jsonl"
    if old.exists() and not (out / "unlisted.jsonl").exists():
        shutil.copy(old, out / "unlisted.jsonl")
    print(json.dumps(e2e.run(run_name, rows, "live", out, max_usd, concurrency=4), indent=2))


async def vi_part(settings, generator, llm_client, e2e):
    rows = {r["financebench_id"]: r for r in e2e.load_fb150()}
    out = []
    for i, (qid, question) in enumerate(VI.items()):
        chunks = e2e.context_chunks("production_single_doc", rows[qid])
        item = {"id": qid, "question_vi": question, "question_en": rows[qid]["question"], "gold_answer": rows[qid]["answer"]}
        for mode in (("think", "tool") if i % 2 == 0 else ("tool", "think")):
            calls = []
            token = llm_client.REQUEST_CALLS.set(calls)
            t0 = time.perf_counter()
            try:
                answer = await generator.generate_answer(question, chunks, None, e2e.MAX_TOKENS, mode=mode)
            finally:
                llm_client.REQUEST_CALLS.reset(token)
            usage = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
            item[mode] = {"answer": answer, "sec": round(time.perf_counter() - t0, 2), "usage": usage, "usd": round(e2e.cost_usd(usage), 6)}
        out.append(item)
        print(f"  vi {i + 1}/20 {qid} think {item['think']['sec']}s tool {item['tool']['sec']}s", flush=True)
    (HERE / "results" / "a_vi.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("usd", round(sum(x[m]["usd"] for x in out for m in ("think", "tool")), 4))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=("single", "multi", "vi"), required=True)
    ap.add_argument("--pilot", type=int, default=0)
    ap.add_argument("--max-usd", type=float, required=True)
    a = ap.parse_args()
    settings, generator, llm_client, calculator, e2e = setup()
    if a.part == "single":
        e2e_part(e2e, settings, "production_single_doc", "a_single", a.pilot, a.max_usd)
    elif a.part == "multi":
        e2e_part(e2e, settings, e2e.MULTI, "a_multi", a.pilot, a.max_usd)
    else:
        asyncio.run(vi_part(settings, generator, llm_client, e2e))


if __name__ == "__main__":
    main()
