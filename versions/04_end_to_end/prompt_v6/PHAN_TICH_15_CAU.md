# 15 câu chạy thử: lỗi, nguyên nhân, đề xuất sửa (23/12/2026, chờ duyệt)

Chấm: 4 tác tử Sonnet 5.6 (`judge_sonnet/`) và chấm tay độc lập (`judge_mine.jsonl`), so bằng `compare_judges.py`. Khớp 29/30 về đúng/sai.

| | Prompt cũ | Prompt mới |
| :-- | :-- | :-- |
| Đúng, theo Sonnet | 13/15 | 11/15 |
| Đúng, theo chấm tay | 13/15 | 12/15 |

## Nguyên nhân từng câu có lỗi

| Câu | Prompt | Lỗi | Nguyên nhân |
| :-- | :-- | :-- | :-- |
| `01865` 3M, loại trừ M&A | cả hai | Không nêu mảng Consumer | Tìm kiếm: trang 25 chứa đáp án không nằm trong 6 đoạn gửi đi (trang 19, 20, 21, 27, 28, 32) |
| `01865` | cũ | 3.2 − 1.4 = 1.8 | Mô hình trừ phần thoái vốn hai lần: "organic" đã loại phần này |
| `01865` | mới | Kết luận Health Care kéo tăng trưởng xuống | Mô hình chọn mảng duy nhất nó thấy; bản nháp không có quy tắc cấm |
| `00807` hệ số thanh toán nhanh | cả hai | 0.85, đáp án 0.96 | Viết công thức "tài sản ngắn hạn trừ hàng tồn kho" nhưng lại tính tiền + chứng khoán + phải thu. Đúng công thức đã viết: (15,754 − 5,280) / 10,936 = 0.96 |
| `00499` thâm dụng vốn | mới | Né kết luận | Quy tắc 9: "no standard definition, say so" bị áp cho từ "capital-intensive"; quy tắc 2 thêm chữ "only" |
| `01226` biên lợi nhuận | mới | "Không đổi ở 20.8 %" | Lấy 20.8 % (2021, số báo cáo) so với 20.8 % (2022, đã loại khoản bất thường). Máy tính đã trả −1.4 nhưng không dùng |
| `01226` | cũ | Nói chênh 1.4 điểm là do làm tròn | Bỏ sót dòng khoản bất thường của 2021 (+1.4) |
| `01858` cổ tức | mới | "−20 ÷ 848 = +2.4 %" | Mô hình gọi máy tính ngược: (848 − 828) / 848 |
| `03029`, `04672` | mới | Thêm phần tính và bảng cho số in sẵn | Bản nháp làm mất dòng cũ "A figure printed … No heading and no table" |
| `01226`, `01858` | mới | Kết quả ở câu mở đầu | Quy tắc 14 ghi "what the reader must know first", mâu thuẫn với "without any result" |

Prompt cũ, 287 câu có phần tính của lượt 13/12: bộ dò chữ thấy 7 câu có từ chỉ chiều hướng ở phần mở đầu (chưa đọc hết từng câu).

## Đề xuất sửa prompt (chữ mới)

**9.**

- Cũ: 9. Follow the question's own formula, output form and rounding exactly. If it gives none, use the standard formula and state it. If the measure has no standard definition, say so, calculate the nearest standard measure, name it correctly, and invite the user to send a formula.
- Mới: 9. Follow the question's own formula, output form and rounding exactly. If it gives none, use the standard formula, state it, and calculate exactly the formula you state. If a ratio or score named in the question has no standard definition, say so, calculate the nearest standard measure, name it correctly, and invite the user to send a formula.

**10.**

- Cũ: 10. Compare like with like: same definition, same length of period, both net or both gross. The figures inside one formula must cover the same period and scope, unless the question asks for a share of a total. If the printed figures differ in this, calculate every side with one formula and also mention the printed one. If you cannot, say in the conclusion that the sides are not fully comparable.
- Mới: 10. Compare like with like: same definition, same length of period, both net or both gross, both as reported or both adjusted. The figures inside one formula must cover the same period and scope, unless the question asks for a share of a total. If the printed figures differ in this, calculate every side with one formula and also mention the printed one. If you cannot, say in the conclusion that the sides are not fully comparable.

**11.**

- Cũ: 11. If a needed figure is not in the excerpts, say first which one was not found. Then answer the other parts and, where it helps, give the nearest printed figure, or the result it leads to, under its real name. Never estimate a missing figure or replace it silently. The same item under another name, or printed rounded, is not missing.
- Mới: 11. If a needed figure is not in the excerpts, say first which one was not found. Then answer the other parts and, where it helps, give the nearest printed figure, or the result it leads to, under its real name. Never estimate a missing figure or replace it silently. Name a highest, lowest or main contributor only when every candidate's figure is there. The same item under another name, or printed rounded, is not missing.

**14.**

- Cũ: 14. Use only the parts the question needs, in this order:
- Mới: 14. When the answer is printed and nothing has to be calculated, state it in one or two sentences, or as a list or table when several items are asked for, without a "Calculation" part. Otherwise use only the parts the question needs, in this order:

**- Opening**

- Cũ: - Opening sentence: what the reader must know first (a missing figure, how periods were matched, anything a note for this question asks you to say), without any result.
- Mới: - Opening sentence, only for a missing figure, how periods were matched, or what a note for this question asks you to say. It gives no result and no direction.

**- "Calculation"**

- Cũ: - "Calculation": the formula in one line, then the steps with the values the tool returned. If a table shows the inputs and results, give only the formula.
- Mới: - "Calculation": the formula in one line, then the steps with the values the tool returned. Show the inputs once, in the steps or in the table.

**- Conclusion**

- Cũ: - Conclusion: one or two sentences that answer exactly what was asked, key result in **bold**. It agrees with the values above it and carries any limit that changes its meaning. No verdict, ranking or direction comes before it; after it, only a question to the user or a closing line that a note asks for.
- Mới: - Conclusion: one or two sentences that answer exactly what was asked, key result in **bold**. It agrees with the values above it and carries any limit that changes its meaning. If the question asks for a judgement, take a side from the common reading of the figures and name the figure it rests on; rule 5 still applies. No verdict, ranking or direction comes before it; after it, only a question to the user or a closing line that a note asks for.

**15.**

- Cũ: 15. A printed fact needs only the sentence that states it. A list gives every item the excerpts name. Leave out what the question did not ask for.
- Mới: 15. A list gives every item the excerpts name. Leave out what the question did not ask for.

**Máy tính**

- Cũ: - A change is the later value minus the earlier one; a growth rate divides it by the earlier value. If the earlier value is zero or negative, give only the amount. Give the change of a percentage in percentage points.
- Mới: - A change is the later value minus the earlier one; a growth rate divides it by the earlier value, so a fall is negative; keep the sign the tool returned. If the earlier value is zero or negative, give only the amount. Give the change of a percentage in percentage points.

## Đề xuất sửa prompt chấm

1. Phần A thêm: `A wrong statement about something the question did not ask for does not change the label; list it under "contradicts".` Lý do: ở `01226`, Sonnet đánh sai prompt mới nhưng đánh đúng prompt cũ, dù cả hai cùng có một ý phụ sai.
2. Phần C thêm: `One formula line, and a conclusion that repeats the key result of a table, are not superfluous.` Lý do: Sonnet ghi "thừa" ở cả những câu trả lời tốt.
3. Phần C thêm: `A 52-week and a 53-week fiscal year are not a mixed basis.` Lý do: một lần báo nhầm ở `07507`.

## Sau khi duyệt (23/12/2026)

- Prompt trong mã nay là bản 21 quy tắc ở `docs/VERSION_4/PROMPT_V6_1_2026-12-23.md`. Câu trả lời `v6` trong `results/run1` là của **bản nháp 18 quy tắc**, không phải bản này.
- Mô tả công cụ `compare` cũng đã đổi và có tác dụng với cả prompt cũ, nên câu trả lời `v5` trong `run1` cũng không dùng lại được. Lần đo sau dùng `--run 2`.
