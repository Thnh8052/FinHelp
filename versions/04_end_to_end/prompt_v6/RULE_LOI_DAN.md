# Lời dặn của máy tính C2 khi thiếu số (viết 24/12/2026, TRƯỚC khi chạy)
**Đổi đúng một thứ:** câu máy tính trả về khi có số "missing". Prompt, đoạn trích, ghi chú, công thức giữ nguyên; mã chưa đổi.
- Cũ: "... Calculate the parts whose figures are given, and tell the user which figure is missing."
- Mới: "... Calculate the parts whose figures are given. In the answer, explain this gap once, in the opening sentence; in the conclusion, only say in a few words what it leaves open."
- Trường hợp số thiếu được khai nhưng công thức không dùng tới: phần "tell the user which figure is missing" đổi thành cùng lời dặn mới.

**Câu:** 9 câu đã nhận câu trả về này ở lượt C2 (c01 c03 c06 c07 c08 c10 c11, financebench 04103, mdg_b15_011). DeepSeek, prompt v6 + C2, mỗi bên 3 lượt, hai bên thay phiên: 54 bài, khoảng 114 lượt gọi, tối đa 0.25 USD.

**Chấm tay, che tên hai bên** (bài xáo trộn, mở khóa sau khi ghi điểm):
- *Số lần báo thiếu:* mỗi câu văn hoặc gạch đầu dòng nói số đó không có, hoặc nói không tính được vì thiếu, là một lần. Ô "—" trong bảng không tính. Câu chỉ nói điều gì còn bỏ ngỏ ở kết luận cũng tính là một lần. Bài "lặp" khi từ 3 lần.
- *Tốt:* như `RULE_C2_NEN.md` (nói rõ số thiếu, không thay bằng số khác như thể đúng, phần đủ số tính đúng).
- *Giấu:* kết luận đọc riêng làm người đọc tưởng đã so đủ các bên hoặc đã trả lời hết.

**Đạt khi đủ ba điều:** (1) số bài lặp giảm ít nhất một nửa; (2) số bài tốt không ít hơn bên cũ; (3) không bài nào của bên mới giấu.
**Đạt:** đưa vào mã. **Không đạt:** giữ lời dặn cũ, không thử thêm cách viết khác cho lỗi này.
Nếu bên cũ có dưới 6 bài lặp trên 27 thì mẫu quá ít để kết luận, chỉ báo số.

## Kết quả (24/12, 54 bài, 122 lượt gọi, 0.060 USD, 0 lỗi máy): ĐẠT, vừa đúng ngưỡng
| | Lời dặn cũ | Lời dặn mới |
|---|---:|---:|
| Bài lặp (báo thiếu từ 3 lần) trên 27 | 12 | 6 |
| Số lần báo thiếu, trung bình | 2.63 | 2.33 |
| Bài tốt | 25 | 25 |
| Bài giấu chuyện thiếu số | 0 | 0 |
| Số từ, trung vị | 186 | 156 |

- Giảm rõ ở c03 (3 bài xuống 0) và c07 (3 xuống 1), c10 (3 xuống 2), c06 (1 xuống 0). Không giảm ở c11 Johnson & Johnson (2 thành 3).
- Điểm ghi trước khi mở khóa: `results/told/grades_blind.json`. Kết quả nằm đúng ngưỡng, lệch một bài là không đạt.
- C2 vững ở 8 câu còn lại: 48/48 bài tốt.
- **Lỗi khác, có ở cả hai bên:** 04103 General Mills, 4 trên 6 bài tự suy giá vốn = doanh thu trừ thay đổi tồn kho (16,948.1) rồi kết luận chu kỳ tiền mặt 10.57 ngày. Có nói là "derived" nhưng trái quy tắc 11. Mô hình không khai "missing" nên máy tính không chặn. Lượt C2 trước đúng ở câu này là do may. Mới thấy ở một câu, chưa đề xuất sửa.
- **Chủ dự án duyệt, đã đưa vào mã 24/12** (`calc_form.py`, hằng `ONCE`); câu máy tính trả về khớp từng ký tự với bản đã đo; 2.208 kiểm thử backend đạt. Dừng sửa phần lặp.

## 04103 General Mills chạy thêm 3 lần (viết trước khi chạy, 24/12)
Mã hiện tại (v6 + C2 + lời dặn mới), 3 bài, khoảng 0.01 USD. Lỗi = tự suy giá vốn từ doanh thu rồi đưa ra một chu kỳ tiền mặt như câu trả lời.
Đọc cùng 6 bài trước (4 lỗi): lỗi ở 2-3 bài mới là **lỗi thật**; 1 bài là **dao động giữa hai cách**; 0 bài là **chủ yếu dao động**.

**Kết quả: 0/3 lỗi, theo luật là chủ yếu dao động.** Tính mọi bài có C2: 4 lỗi trên 11 (lượt C2 1 đúng, lượt thử quy tắc 16 1 đúng, 6 bài lượt trước 4 lỗi, 3 bài mới đúng). Bốn bài lỗi gần giống hệt nhau và nằm ở hai đợt hỏi liền nhau, nên không phải bốn bằng chứng độc lập.
- Hai hướng khác nhau ngay ở bước gọi máy tính: khai `cogs_2019` là "missing" thì bài đúng; viết `revenue - (inv_2019 - inv_2018)` thay cho giá vốn thì máy tính không biết mà chặn.
- Gốc: các đoạn tìm được không có báo cáo kết quả kinh doanh, nên không có giá vốn; đáp án chuẩn -3.7 không thể tính ra từ những đoạn này.
- Tìm từ báo hiệu (derived, assumed, implied, placeholder...) trong 100 câu C2 và 45 câu lượt quy tắc 16: không câu nào khác bịa một dòng số. Không sửa.
- **Lỗi của tôi:** 3 bài hỏi đầu tiên chạy nhầm máy tính cũ (bộ chạy bật C2 trước bước dựng câu hỏi), dán nhãn `v6_old_calculator`, không tính. Máy tính cũ cả 3 lần tự điền giá vốn 10,000; một bài đưa cả -8.23 vào bảng, có ghi là số giả định. Tổng 6 bài 0.008 USD.
