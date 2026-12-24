# Mã tự viết phần "Cách tính" (viết 24/12/2026, TRƯỚC khi chạy)
**Đổi một thứ:** mô hình không viết phần tính nữa; mã dựng phần đó từ các lượt gọi `calculate` (tên số, giá trị in, công thức, kết quả). Chỉ làm trên bản sao, mã backend chưa đổi. Ba chỗ chữ:
- Quy tắc 16, dòng "Calculation" thay bằng: "No calculation, formula or steps: they are shown under the answer, taken from `calculate`. If the measure has several definitions, say in a few words which one you used."
- Yêu cầu tiếng Việt: bỏ `, with "Cách tính" as the label of the calculation`.
- Mô tả tên số trong máy tính: "Line item in full words, in the question's language, then period and unit, joined by underscores, e.g. total_debt_FY2031_USDm; add the company when there are several. The user reads this name."

**20 câu, Haiku 5.5, mức suy nghĩ thấp, 0 lượt gọi API trả tiền:** 15 câu tiếng Anh bốc ngẫu nhiên (seed 1224; 7 FinanceBench, 8 nhiều báo cáo) trong 227 câu có phần tính và có lượt gọi máy tính; 5 câu tiếng Việt cần tính (e270 e271 e284 e285 e296 của `key_vi.json`).

**Đạt khi đủ bốn điều (đọc tay cả 20 bài):**
1. Ít nhất 18 bài không tự viết phép tính.
2. Ít nhất 18 bài có tên số đọc hiểu được (đủ chữ; câu tiếng Việt thì tên tiếng Việt).
3. Nhiều nhất 5 bài còn một số lặp từ 3 lần trong câu trả lời (không kể phần mã viết).
4. Không bài nào sai kết quả vì thay đổi này, và mọi kết quả tính nêu ở kết luận đều có dòng tương ứng trong phần mã viết.
**Đạt:** xin duyệt làm trong mã, rồi đo trên DeepSeek. **Không đạt:** nêu chỗ hỏng, không đưa vào mã. Haiku không phải DeepSeek.

## Kết quả (24/12, Haiku 5.5, 20 bài, 0 lượt gọi API trả tiền): KHÔNG ĐẠT (điều 2 và 4), ý tưởng vẫn dùng được
| Điều | Kết quả | |
|---|---|---|
| 1. Không tự viết phép tính (cần 18) | 19 (k07 viết công thức bằng chữ) | đạt |
| 2. Tên số đọc hiểu được (cần 18) | 13 | **không đạt** |
| 3. Bài còn số lặp từ 3 lần (tối đa 5) | 2 (k12, k16) | đạt |
| 4. Không sai vì thay đổi; mọi kết quả ở kết luận có dòng tính | 0 bài sai; k06 thiếu dòng cho "0.3 điểm phần trăm" | **không đạt** |

- Tên hỏng: viết tắt k10 (`dc`, `cl`, `gm`), k14 (`rpe`); câu tiếng Việt mà tên tiếng Anh k02, k06; tiếng Việt không dấu k04, k07, k15. Haiku gõ tên qua dòng lệnh nên việc mất dấu có thể do cách thử.
- Mã dựng còn hỏng: chênh lệch hai số phần trăm hiện là 0.004 thay vì 0.4 điểm phần trăm (k05, k11, k13); in một dòng vô nghĩa khi "phép tính" chỉ là một số (k17); hai cách tính cùng một kết quả đều hiện (k03).
- k02, k03, k04, k13: các số đầu vào không còn ở đâu trong câu trả lời ngoài phần mã viết, nên mục này phải dễ thấy.
- k07 (CVS) dùng lãi vay ròng cho 2015: cả v5 và v6 trên DeepSeek cũng ra 0.5% và 1.2%, không phải do thay đổi này.
- 15 câu tiếng Anh giống nhau: số bài lặp là 8 ở DeepSeek v6, 2 ở đây. Hai mô hình khác nhau, chỉ để tham khảo.
- Bài trả lời: `results/cach_tinh/`; xem lại bằng `haiku/show_calc.py`.

## Lượt 2 (24/12, ghi trước khi chạy): thêm ô `label`
Cùng 20 câu, cùng lời nhắc quy tắc 16, Haiku 5.5, 0 lượt gọi API trả tiền. Khác lượt 1:
1. `name` trở lại như trong mã; thêm ô bắt buộc `label`: "What the user reads for this figure: the line item in full words, in the question's language, with its period, e.g. Total debt, FY2031; add the company when there are several."
2. Haiku gửi lời gọi máy tính bằng JSON, để chữ có dấu không bị mất do cách thử.
3. Mã dựng: % và điểm phần trăm làm tròn 2 chữ số, bỏ dòng chỉ có một số, đơn vị theo ngôn ngữ câu hỏi.
4. Prompt nay có thêm câu nhắc dấu (đã vào mã); lượt 1 chưa có.
Điều kiện đạt giữ nguyên bốn điều như lượt 1 (điều 2 chấm trên `label`).

### Kết quả lượt 2 (đọc tay 20 bài): ĐẠT 3 trên 4 điều, theo quy tắc là CHƯA ĐẠT
| Điều | Lượt 1 | Lượt 2 | |
|---|---:|---:|---|
| 1. Không tự viết phép tính (cần 18) | 19 | 19 (k03 viết công thức và phép cộng) | đạt |
| 2. Tên đọc hiểu được (cần 18) | 13 | 19 (k06: tên tiếng Anh trong câu tiếng Việt) | đạt |
| 3. Bài còn số lặp từ 3 lần (tối đa 5) | 2 | 1 (k03) | đạt |
| 4a. Bài sai do thay đổi | 0 | 0 | đạt |
| 4b. Bài có kết quả không có dòng tính (phải 0) | 1 | 3: k06 "0.3 điểm phần trăm", k14 "135.14", k20 "590,507" | **không đạt** |

- 4b: mô hình tự trừ hai kết quả thay vì gọi máy tính. Trên DeepSeek chuyện này đã có sẵn: 25 trong 286 bài có phép tính của lượt 350 câu có số ở kết luận không in trong tài liệu và không do máy tính trả về (đếm bằng mã; đọc 14 bài: chủ yếu là chênh lệch điểm phần trăm và số bình quân). Tính nhẩm từ số đã làm tròn gây lệch 0.1: 00684 ghi 0.9, đúng là 0.84; 00585 ghi 15.3, đúng là 15.38.
- Mã hiển thị còn phải sửa: thiếu đơn vị khi trừ hai phần trăm ghi trần (k02, k05, k13), "%" thay cho điểm phần trăm (k07), đầu vào chưa làm tròn 8.5189768977 (k02, k14), "(USD millions)" lặp làm dòng dài.
- Bài trả lời: `results/cach_tinh_2/`; công cụ `haiku/tool_label.py`; dựng lại bằng `haiku/build_calc.py <main> <folder> label`.
