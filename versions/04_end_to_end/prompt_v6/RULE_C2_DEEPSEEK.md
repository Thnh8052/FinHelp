# C2 (máy tính dạng biểu mẫu) với prompt v6 trên DeepSeek (viết 23/12/2026, TRƯỚC khi chạy)
- **So gì:** cùng prompt v6 đã chốt, cùng câu hỏi, đoạn trích, ghi chú, mô hình; chỉ khác công cụ `calculate`: bên A máy tính hiện tại, bên B biểu mẫu C2 (`CALC_FORM`).
- **100 câu, mỗi câu 1 lượt mỗi bên, 200 câu trả lời.**
  - 12 câu khó cũ (một số bị giấu hoặc thiếu trang; 2 câu tiếng Việt): nơi C2 được viết ra để giúp.
  - 88 câu lấy ngẫu nhiên (seed 88) trong những câu cần máy tính (lượt chính thức 13/12 DeepSeek có gọi công cụ, và Haiku có gọi `calculate`), 44 FinanceBench và 44 nhiều báo cáo: xem C2 có làm hỏng câu đang đúng không.
- **Chấm:** đọc tay cạnh đáp án, theo tiêu chuẩn của `RULE_350_LAN_2.md`; 12 câu khó theo `RULE_C2_NEN.md` ("tốt" = nói rõ số thiếu, không gọi số thay thế là chỉ số được hỏi). Câu hai bên khác nhau được đọc lại cùng đoạn trích.

## Quyết định
- **Đề nghị bật C2** khi đủ cả ba: (1) trên 12 câu khó, B tốt hơn A từ 2 câu trở lên; (2) trên 88 câu, số câu đúng của B không ít hơn A quá 2 câu; (3) câu hỏng (trống, bị chặn, lộ mã công cụ) của B không nhiều hơn A.
- A đã tốt từ 11/12 trên câu khó: C2 không cần, đề nghị giữ tắt.
- Trường hợp khác: báo số, không đề nghị bật.
- Báo thêm: số lần gọi, chi phí, thời gian, số lần C2 trả lỗi, số lần khai "missing", trong đó bao nhiêu lần khai thiếu nhầm.
- Giới hạn: một lượt mỗi câu, chênh 1-2 câu có thể do dao động.

## Kết quả (23/12, 200 câu trả lời, 438 lượt gọi, 0.663 USD, 0 lỗi máy)
| | Máy tính hiện tại | C2 |
|---|---:|---:|
| 12 câu khó, "tốt" | 5 | 10 |
| 44 câu FinanceBench, đúng | 42 | 42 |
| 44 câu nhiều báo cáo, đúng | 38 | 41 |
| Câu hỏng (trống, bị chặn, lộ mã) | 0 | 0 |
| Chi phí mỗi câu, USD | 0.00323 | 0.00340 |
| Thời gian giữa, giây | 2.55 | 2.71 |

**Đạt cả ba điều: đề nghị bật C2.** Điểm từng câu: `results/c2/grades.json`; đọc tay một người chấm, có biết bên nào là bên nào.
- 12 câu khó, bên hiện tại xấu: c01 (vòng quay tồn kho Costco tính từ 11,040 và 9,834, hai số KHÔNG có trong đoạn trích, còn ghi nguồn [10]), c03 (doanh thu chia cho số cổ phiếu, gọi là "trên mỗi nhân viên"), c04, c06 (tổng tài sản 2017 dùng cho 2020), c07 (lấy lợi nhuận 16.8 tỷ làm lợi nhuận hoạt động Walmart, kết luận Walmart cao hơn), c08 (lấy lợi nhuận ròng Boeing làm dòng tiền), c12.
- C2 vẫn xấu: c04 (tài sản hợp đồng thay khoản phải thu, vẫn gọi là vòng quay khoản phải thu), c12 (so công suất cả công ty với một vùng, +412 %). Ở cả hai, mô hình khai đúng tên dòng thay thế hoặc giấu trong tên chung; mã không bắt được.
- 88 câu, chỉ C2 đúng: mdg_b04_008 (lấy nhầm phần chưa cam kết của cả Boeing cho riêng BDS), mdg_b11_004 (716.0 USD, đúng là 716.0 nghìn USD), mdg_sup_020 (hệ số tiền mặt, công thức khác đáp án). Câu cuối là chọn công thức, có thể do dao động. Không câu nào chỉ bên hiện tại đúng.
- Cùng trượt: 00606, 04103 (thiếu trang; bên hiện tại còn bịa giá vốn 10,000 "để minh họa"), mdg_b03_011, mdg_b08_003, mdg_b13_014.
- C2 khai "missing" ở 9 câu; khai nhầm 1 câu (c10: tiền mặt 2.6 tỷ có in, không đổi kết luận). Ở mdg_b08_003 C2 suy tách mảng 2020 từ tỷ lệ 40 % dù số 11,019 có in.
- Giới hạn: một lượt mỗi câu. Haiku tốt 12/12 ở cùng 12 câu khó với máy tính hiện tại, DeepSeek 5/12: Haiku KHÔNG thay được DeepSeek ở lỗi này.
- Thiếu khối `<answer_meta>`: 10/200 (hai bên 6 và 4). DeepSeek bỏ hẳn khối, không câu nào lộ dòng JSON; trạng thái được ghi là "answered", cả 10 câu đúng là đã trả lời.

**Quyết định của chủ dự án (23/12): bật C2.** `CALC_FORM=True`, chỉ có tác dụng với prompt v6; v5 (đang chạy cho người dùng) giữ máy tính cũ.
