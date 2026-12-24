# Kết quả 350 câu: bản cũ (v5) so với bản mới (v6 + C2), 24/12/2026

344 câu được hỏi thật ở mỗi bản, cùng đoạn tài liệu, cùng ngày, cùng mô hình; 6 câu còn lại trả lời bằng mã nên hai bản như nhau. Chi phí 2.51 USD (trả lời 2.377, chấm 0.131).

**Kết luận theo RULE.md: ĐẠT.** FinanceBench 125 (cần 124), tổng không thấp hơn v5, không câu nào hỏng, đọc tay không thấy kiểu sai số mới nào lặp ở 3 câu trở lên.

| | v5 | v6 + C2 |
|---|---:|---:|
| Chấm máy, trên 350 | 306 | 314 |
| – FinanceBench, trên 150 | 125 | 125 |
| – nhiều báo cáo, trên 200 | 181 | 189 |
| Đọc tay, trên 344: đúng | 304 | 310 |
| – đúng hướng nhưng số theo cách tính khác đáp án | 22 | 20 |
| – sai | 13 | 7 |
| – nói không tìm thấy | 5 | 7 |
| Độ dài giữa, số từ | 258 | 125 |
| Bước tính viết sai (mã đếm) | 7 | 1 |
| Thiếu dòng ghi chú cho máy | 29 | 11 |
| – trong đó thực ra chưa trả lời được mà bị ghi "đã trả lời" | 1 (Verizon) | 0 |

**Chưa chắc hơn về thống kê.** Máy chấm khác nhau ở 20 câu (v6 đúng 14, v5 đúng 6), p khoảng 0.12. Đọc tay khác nhau ở 10 câu (8 so với 2), p khoảng 0.11. Đây là một lượt chạy, và các câu này đã được dùng khi sửa prompt.

## Cách đọc tay
Đọc cả 688 bài với tên bản bị che, ghi điểm xong mới mở khóa (`hand_grades_blind.txt`). Che chỉ được một phần vì hai bản có dáng bài khác nhau. Sau khi mở khóa có sửa 4 điểm (đúng → số theo cách tính khác) để hai bài cùng câu được xử như nhau: A314, A346, A371, A645; ba điểm thuộc v6, một thuộc v5. Bản đã sửa: `hand_grades.txt`. Bảng ghép: `hand_table.py`.

## Câu sai khi đọc tay
**v5 (13):** tính ngược chiều (b11_001), 8,858 − 2,236 viết thành 6,245 (b19_005), sai 10 lần (b17_007), lấy số toàn công ty làm số một mảng (b05_004), đọc lỗ thành lãi (b16_005), trung bình sai cách (03849), thay dòng thiếu bằng dòng khác (00216, 00606), thiếu phần chia mảng (b08_003), và 4 câu cả hai bản cùng sai.

**v6 (7):** 11,512 + 2,763 − (5,207) ra 19,482 (03620), cộng thêm khấu hao nội dung DVD (04458), lấy EBITDA thay EBIT (01911), và 4 câu cả hai bản cùng sai.

**Cả hai cùng sai (4):** 02419 (đáp án Pfizer/Upjohn đáng ngờ), 01290 (khách hàng Boeing, không nhắc hãng bay), b04_006 (tiền mua cả năm chia cho số cổ phiếu một quý), b04_011 (hỏi không nêu tên công ty, chỉ trả lời Lockheed).

**Không tìm thấy:** 5 câu trùng nhau ở hai bản. Đã tra đoạn tài liệu được đưa vào: phần cần dùng không có trong đó, nên đây là lỗi tìm kiếm, không phải lỗi trả lời.

## Lỗi của máy tính C2
Số trong ngoặc được hiểu là số âm. Nếu biểu thức lại trừ số đó thì thành cộng. Có 8 trong 638 lần tính trừ một số âm; 7 lần đúng ý (ví dụ 127 − (373) = 500), 1 lần sai (03620). Chưa sửa.

## Cộng dồn sau khi thêm câu nhắc dấu (chủ đề tài đồng ý 24/12)
Câu nhắc "Before calling it, check the signs: a figure printed in brackets is negative." vào mã sau lượt chạy này. Trong lượt chạy chỉ có một câu sai dấu (03620, PepsiCo); chạy lại 3 lượt với câu nhắc đều ra 9,068, đúng đáp án (`RULE_NHAC_DAU.md`, `results/sign/deepseek.jsonl`).

| | Gốc (đo trọn 350) | Cộng dồn |
|---|---:|---:|
| Chấm máy, trên 350 | 314 | 315 |
| Đọc tay, trên 344: đúng | 310 | 311 |

315 và 311 **không phải** kết quả của một lượt chạy trọn vẹn: chỉ câu sai được chạy lại nên điểm chỉ có thể tăng; ba bài chạy lại đối chiếu bằng số với đáp án, chưa qua máy chấm. 349 câu còn lại chưa đo với câu nhắc, trừ 5 câu đối chứng (15/15 đúng số ở cả hai bên). Khi báo cáo, luôn ghi kèm số gốc.
