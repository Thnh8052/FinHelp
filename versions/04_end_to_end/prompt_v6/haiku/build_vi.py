"""12 questions of e251-e350 in Vietnamese, with the same excerpts and today's notes and prompt (../RULE_TIENG_VIET.md). 0 API calls.
python haiku/build_vi.py <main folder> <isolated folder> [key file]"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
Q = {"e307": "Chi tiêu vốn (capex) năm tài chính 2018 của 3M là bao nhiêu triệu USD? Hãy trả lời dựa trên số liệu trong báo cáo lưu chuyển tiền tệ.",
     "e263": "Block hoàn tất việc mua lại Afterpay Limited vào ngày nào, và mỗi cổ phiếu Afterpay được đổi lấy bao nhiêu cổ phiếu phổ thông loại A của Block nếu cổ đông chọn nhận cổ phiếu?",
     "e284": "Tỷ số dòng tiền hoạt động năm tài chính 2017 của Adobe là bao nhiêu? Tỷ số này được định nghĩa là: dòng tiền từ hoạt động kinh doanh / tổng nợ ngắn hạn. Làm tròn đến hai chữ số thập phân. Hãy dùng số liệu chủ yếu trong báo cáo lưu chuyển tiền tệ và bảng cân đối kế toán.",
     "e296": "Chi phí lãi vay tính theo phần trăm doanh thu của CVS Health thay đổi thế nào từ năm tài chính 2015 đến năm tài chính 2019?",
     "e270": "So sánh biên lợi nhuận hoạt động của FedEx năm tài chính 2023 với của Amcor năm tài chính 2022. Công ty nào có lãi hơn ở cấp hoạt động, và hơn bao nhiêu điểm phần trăm?",
     "e285": "So sánh mức độ thâm dụng vốn (chi tiêu vốn trên doanh thu) của Lockheed Martin năm 2015, Lockheed Martin năm 2019 và Boeing năm 2016. Mức nào cao nhất?",
     "e271": "Trong tất cả báo cáo năm tài chính 2015 đã chọn, hãy xếp hạng các công ty theo biên lợi nhuận hoạt động, từ cao xuống thấp.",
     "e302": "Trong tất cả báo cáo năm tài chính 2021 đã chọn, hãy xếp hạng các công ty theo biên lợi nhuận ròng, từ cao xuống thấp.",
     "e308": "So sánh doanh thu năm tài chính 2021 của Microsoft với doanh thu năm tài chính 2021 của Alphabet.",
     "e297": "Lợi nhuận ròng năm tài chính 2018 là bao nhiêu triệu USD?",
     "e310": "Tính đến quý 1 năm tài chính 2023, vì sao Pepsico nâng dự báo cả năm 2023?",
     "e275": "Biên lợi nhuận hoạt động của Adobe có đang cải thiện tính đến năm tài chính 2022 không? Nếu biên lợi nhuận hoạt động không phải chỉ số hữu ích cho một công ty như thế này thì nói rõ và giải thích vì sao."}
v.settings.GENERATION_PROMPT = "v6"
rows = sorted([("fb", r) for r in v.e2e.load_fb150()] + [("gold", r) for r in v.e2e.load_gold_v2()], key=lambda x: x[1]["financebench_id"])
random.Random(350).shuffle(rows); item = {f"e{n:03d}": r for n, r in enumerate(rows, 1)}
unlisted = {r["id"]: r["unlisted"] for r in v._lines(v.UNLISTED) if r["arm"] == "approved" and r["set"] == "gold_v2"}
names = list(Q); random.Random(12).shuffle(names); key = {}
(O / "items").mkdir(parents=True, exist_ok=True); (O / "answers").mkdir(exist_ok=True)
for n, e in enumerate(names, 1):
    s, row = item[e]; u = unlisted.get(row["financebench_id"], []); req, old = (v.requests(s, {**row, "question": q}, u)["v6"] for q in (Q[e], row["question"]))
    assert req["chunks"] == old["chunks"], e
    msgs = g.tool_messages(req["messages"]); assert g.LANGUAGE_VI_V6.strip() in msgs[0]["content"] and "win over" not in msgs[0]["content"] and Q[e] in msgs[-1]["content"], e
    (O / "items" / f"v{n:02d}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
    key[f"v{n:02d}"] = {"e": e, "question": Q[e], "english": row["question"], "gold": row.get("answer"), "notes": req.get("notes"), "notes_en": old.get("notes")}
(H / (sys.argv[3] if len(sys.argv) > 3 else "key_vi.json")).write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
for k, x in key.items(): print(k, x["e"], "|", x["english"][:200], "\n   GOLD", str(x["gold"])[:260], "\n   NOTES", x["notes"], "\n   EN   ", "same" if x["notes"] == x["notes_en"] else x["notes_en"])
