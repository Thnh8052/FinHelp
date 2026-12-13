# Mốc so sánh tầng câu trả lời, FinanceBench 150 (13/12/2026)

Backend: tag `thesis-freeze-2026-12-13` (main 43309d6). Cùng chế độ trả lời (tool, prompt v5, deepseek-flash) và cùng bộ chấm `judge.py` (sai số 2 %) như lượt 10/12.
Cột "Hệ thống" = câu trả lời lưu ngày 10/12 (`results/single`); 10 câu thử dựng lại trên tag cho request giống hệt (replay 10/10, 0 câu lệch).

| Cấu hình | Đoạn gửi cho mô hình | Đúng | Sai | Không trả lời |
|---|---|---|---|---|
| Không tài liệu (`own_knowledge`) | không có | 67 (44,67 %) | 76 | 7 |
| Truy xuất nền (`paper_baseline`) | 6 đoạn của cấu hình nền theo bài FinanceBench | 70 (46,67 %) | 39 | 41 |
| **Hệ thống** (`single`) | 6 đoạn của cấu hình cuối | **123 (82,00 %)** | 24 | 3 |
| Cấp sẵn trang bằng chứng (`oracle_pages`) | đúng các trang bằng chứng | 130 (86,67 %) | 20 | 0 |

Chênh lệch ghép cặp của hệ thống (bootstrap 10.000 lần, seed 20261213, khoảng tin cậy 95 %):
- so với không tài liệu: +37,33 điểm [+28,67; +46,00], +61 / −5 câu
- so với truy xuất nền: +35,33 điểm [+27,33; +43,33], +56 / −3 câu
- so với cấp sẵn trang: −4,67 điểm [−9,33; 0,00], +3 / −10 câu

Theo nhóm câu (số câu đúng: không tài liệu / truy xuất nền / hệ thống / cấp sẵn trang):
- một trang (115): 54 / 59 / 97 / 100
- nhiều trang (35): 13 / 11 / 26 / 30
- metrics-generated (50): 28 / 30 / 46 / 49; domain-relevant (50): 25 / 17 / 36 / 37; novel-generated (50): 14 / 23 / 41 / 44

Nguyên nhân sai chính (trường `cause`, không đổi nhãn):
- không tài liệu: sai con số 36, thiếu phần 21, sai kết luận 16
- truy xuất nền: không tìm thấy số liệu 48, thiếu phần 16, khác định nghĩa 9
- hệ thống: khác định nghĩa 10, thiếu phần 7
- cấp sẵn trang: khác định nghĩa 11; 13 câu sai ở cả bốn cấu hình

Lưu ý khi đưa vào luận văn:
- Không tài liệu đúng 44,67 %, cao hơn nhiều so với 9 % của GPT-4-Turbo trong bài FinanceBench: mô hình mới hơn, prompt cho phép tự trả lời, và bộ đề công khai từ 2023 nên có thể đã nằm trong dữ liệu huấn luyện. Phần lớn câu đúng là câu kiến thức phổ thông; câu cần số chính xác thường sai con số.
- Hệ thống thiếu 7 câu so với cấp sẵn trang (+3 / −10): đây là phần mất do truy xuất.

Chi phí: câu trả lời 0,561 USD + chấm 0,069 USD = 0,63 USD (cộng lượt thử 10 câu: 0,035 USD).
