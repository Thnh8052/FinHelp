"""VT-13, Vietnamese questions: one tool round, then the new closing conversation. Is the answer still in Vietnamese? (PAID, about 0.015 USD)"""
import asyncio, json
import run as R
from app.modules.query_router.input_policy import decide
Q = [("single_tag", "financebench_id_06655", "Số ngày phải trả (DPO) của Amazon năm tài chính 2017 là bao nhiêu? DPO = 365 * (trung bình khoản phải trả năm 2016 và 2017) / (giá vốn hàng bán 2017 + thay đổi hàng tồn kho từ 2016 đến 2017). Làm tròn đến hai chữ số thập phân."),
     ("single_tag", "financebench_id_03849", "Trung bình 3 năm 2018 đến 2020 của tỷ lệ chi đầu tư tài sản cố định trên doanh thu của MGM Resorts là bao nhiêu phần trăm?"),
     ("multi_tag", "mdg_b20_001", "So sánh biên lợi nhuận hoạt động của FedEx năm 2023 với Amcor năm 2022. Công ty nào cao hơn và cao hơn bao nhiêu điểm phần trăm?")]


async def main():
    for c, i, q in Q:
        chunks = R.request(c, i)["chunks"]
        msgs = R.generator.build_messages(R.generator.build_context(chunks), q, c == "multi_tag", [])
        real = R.new.MAX_TOOL_ROUNDS
        R.new.MAX_TOOL_ROUNDS = 1  # the closing conversation right after the first tool round
        try:
            r = await R.whole({"messages": msgs}, q)
        finally:
            R.new.MAX_TOOL_ROUNDS = real
        with open(R.HERE / "results_vi.jsonl", "a", encoding="utf8") as f:
            f.write(json.dumps({"config": c, "id": i, "question": q, **r}, ensure_ascii=False) + "\n")
        print("\n##", i, "calls", r["calls"], r["seconds"], r["cost_usd"], "MARKUP" if "DSML" in r["text"] else "clean", "\n", r["text"][:1500])
asyncio.run(main())
