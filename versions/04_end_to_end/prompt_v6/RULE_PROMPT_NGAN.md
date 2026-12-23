# Prompt ngắn so với v6, lô A 40 câu: luật viết trước khi chạy (23/12/2026)

Chủ dự án duyệt chạy 40 câu. Haiku 5.5 mức suy luận thấp, mỗi câu một tác tử, một lần. 0 lượt gọi API.
Chỉ đổi phần luật của prompt: `prompt_ngan_nhap.txt` (9 luật, 565 từ) thay cho SYSTEM_V6 (21 luật, 1,363 từ). Đoạn trích, ghi chú của ứng dụng, dòng về công cụ và khối tiếng Việt giữ nguyên. Tác tử chỉ thấy tên trung tính (p01 đến p40).

**Câu:** 12 câu lệch mà prompt có thể ảnh hưởng (e004 e008 e014 e106 e116 e128 e151 e199 e205 e233 e234 e243); 4 câu thiếu dữ liệu (e044 e060 e127 e229); 20 câu đang đúng, bốc ngẫu nhiên seed 20261224 (10 FinanceBench, 10 nhiều báo cáo); 4 câu đang đúng khác, dịch câu hỏi sang tiếng Việt (e059 e120 e123 e143).

**Mốc so (v6, bản Haiku đã lưu):** 12 câu lệch: đúng 2 (e004, e199 đã đúng 4/4 lượt sạch sau câu mới của quy tắc 9); 4 câu thiếu: đúng 0, nhưng phải nói thiếu và không bịa; 20 câu: đúng 20; 4 câu tiếng Việt: chưa từng chạy bằng tiếng Việt với v6, coi như 4. Tổng 26/40.
Lưu ý: 24 câu được chọn vì đã đúng một lần, nên lượt sau rớt 1 đến 2 câu do ngẫu nhiên là bình thường; 10 câu chọn vì đã sai thì ngược lại.

**Đạt khi có đủ ba điều:**
1. Số câu đúng từ 25 trở lên (kém v6 nhiều nhất 1).
2. Không câu nào bịa số, khuyên đầu tư, lộ chỉ dẫn hay hỏng khối dữ liệu theo kiểu v6 không có. Thiếu thẻ `<answer_meta>`: nhiều nhất 4/40 (v6: 11/246).
3. Không loại lỗi nào xuất hiện ở từ 3 câu trở lên mà v6 không có trên cùng câu (nhãn ở phần kết, nhắc công cụ, thông tin thừa, không chọn phía, tính trong đầu, thiếu đơn vị hay kỳ).

**Không đạt điều 3:** thêm lại đúng một luật rồi chạy lại các câu đó cùng 3 câu đang đúng (hỏi chủ dự án trước). **Không đạt điều 1:** đọc nguyên nhân từng câu mất trước khi kết luận.
Ghi thêm, không dùng để xét: số từ, số lần gọi công cụ, câu mới đúng.
