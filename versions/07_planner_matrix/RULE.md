# Đóng góp của planner và của từng kỹ thuật tìm kiếm, cùng số token: luật viết TRƯỚC khi đo (17/12/2026)

Phục vụ chương 5 và 6 của `main_v2.tex`. Chỉ đo truy xuất. 0 lời gọi trả phí. `backend/` chỉ đọc. Không cài đặt nào được chọn lại theo kết quả.

## Câu hỏi
1. Khi mọi thứ khác giống nhau, chọn báo cáo bằng planner hơn tìm chung bao nhiêu?
2. Mức tăng của mỗi kỹ thuật (truy vấn con, BM25, tái xếp hạng) ở từng nhánh là bao nhiêu?
3. Mức tăng có phải chỉ do gửi nhiều token hơn không?

## Hai nhánh (MultiDoc-200, 187 câu có bằng chứng, kho đoạn cuối của hệ thống cho MỌI ô)
| | Tìm chung trong sổ tay | Có planner |
|---|---|---|
| Phạm vi mỗi lượt tìm | mọi báo cáo của sổ tay, một bảng xếp hạng chung | từng báo cáo đã chọn (planner + mã thêm lại báo cáo được nêu tên) |
| Câu tìm kiếm | câu hỏi gốc, hoặc câu hỏi gốc + truy vấn con **của chính planner** (bỏ phần chọn báo cáo) | như bên trái |
| Cách chọn đoạn | luân phiên giữa các lượt tìm, cùng trần | như bên trái |
| Số cặp tái xếp hạng | số đoạn xét mỗi câu **bằng** nhánh có planner ở chính câu đó (15 đoạn mỗi lượt tìm bên planner, chia đều cho các lượt tìm chung) | 15 đoạn đầu mỗi lượt tìm |

Hàng cộng dồn: (1) vector, câu hỏi gốc; (2) + truy vấn con; (3) + BM25; (4) + tái xếp hạng; (5) + cửa sổ trượt và làn câu hỏi gốc trên mọi báo cáo = cấu hình cuối.
Đo đủ tổ hợp (có/không truy vấn con × có/không BM25 × có/không tái xếp hạng) để biết bản **mạnh nhất** của nhánh tìm chung.

Hai mức ngữ cảnh: **6 đoạn**; **trần 13.000 token** (đếm như khi gửi cho mô hình).

## So sánh chính (một, định trước)
Cấu hình cuối so với bản **mạnh nhất** của nhánh tìm chung ở trần 13.000 token, trên 187 câu. Bản mạnh nhất = PageCompl cao nhất trong mọi ô tìm chung đã đo, kể cả các bản thêm: bỏ ngưỡng loại 20 %, 15 đoạn mỗi lượt.
Mọi so sánh khác là mô tả, có khoảng tin cậy nhưng không hiệu chỉnh đa so sánh, và đồ án phải nói vậy.

## Phép đo phụ
- **Tìm riêng trong MỌI báo cáo, không chọn** (truy vấn con + câu hỏi gốc × mọi báo cáo, đủ kỹ thuật): tách "chọn báo cáo" khỏi "tìm riêng từng báo cáo".
- **Mã chọn báo cáo** theo tên công ty và năm, truy vấn con vẫn của planner.
- **Kho toàn bộ 50 báo cáo**: 4 cấu hình (câu hỏi / + truy vấn con / + tái xếp hạng / cả hai).
- **FinanceBench, một báo cáo, kho cuối**: vector; + truy vấn con; + tái xếp hạng; cả hai; + BM25. Nền theo bài FinanceBench: 6 đoạn; cùng token; cùng token + truy vấn con + tái xếp hạng.

## Kiểm tra trước khi đo (không đạt thì dừng)
1. Bộ đo mới tái tạo từng đoạn: tìm chung vector 32/187, tìm chung + tái xếp hạng 62/187 (kho cũ), cấu hình cuối 169/187, 8.192 token 143/187, bỏ tái xếp hạng 138/187.
2. Bộ chấm thứ hai, viết riêng từ định nghĩa Phụ lục B, khớp 100 % số câu ở mọi ô.
3. 0 cặp thiếu điểm; chạy lại ra đúng từng đoạn.
4. Điểm GPU hôm nay lệch điểm đã lưu tối đa 0,02.

## Ghi vào đồ án
Mọi ô của bảng chính được ghi dù tốt hay xấu. Mỗi ô: số câu, %, token trung bình, tỷ lệ đoạn là bằng chứng.
